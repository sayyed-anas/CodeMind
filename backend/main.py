"""Account-scoped API. Serve with one Uvicorn worker."""

from contextlib import asynccontextmanager
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4
import asyncio
import json
import os
import time
import threading
import logging

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, File, Form, UploadFile, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from typing import Literal, Annotated
from fastapi import Depends

from .overview import overview
from . import answers
from .search import ROOT, build, local_answer, call_trace

load_dotenv(ROOT / ".env")
from . import store, demo, ingest, auth

jobs = {}
pool = ThreadPoolExecutor(max_workers=1)
write_lock = threading.Lock()


@asynccontextmanager
async def lifespan(app):
    store.initialize()
    if not store.SERVERLESS:
        demo.template()
    yield


app = FastAPI(title="CodeMind", lifespan=lifespan)
app.include_router(auth.router)
Owner = Annotated[str, Depends(auth.current)]
queue_lock = threading.Lock()


@app.middleware("http")
async def local_origin(request: Request, call_next):
    origin = request.headers.get("origin")
    external = request.base_url.replace(scheme="https") if store.SERVERLESS else request.base_url
    expected = os.getenv("PUBLIC_ORIGIN") or str(external).rstrip("/")
    if (
        origin
        and origin != expected.rstrip("/")
        or request.headers.get("sec-fetch-site") == "cross-site"
        and request.url.path.startswith("/api/")
    ):
        return JSONResponse(
            {"detail": "Use the same origin as the local app."}, status_code=403
        )
    if (
        request.method == "POST"
        and request.url.path.rstrip("/") in {"/api/auth/login", "/api/auth/register"}
        and request.headers.get("content-type", "").split(";")[0].lower()
        != "application/json"
    ):
        return JSONResponse({"detail": "JSON required."}, status_code=415)
    if (
        request.url.path.startswith("/api/")
        and int(request.headers.get("content-length", "0") or 0)
        > ingest.MAX_ZIP + 65536
    ):
        return JSONResponse({"detail": "Upload too large."}, status_code=413)
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "private, no-store"
        response.headers["Vary"] = "Cookie, X-CM-Session"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; font-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    )
    return response


def snapshot(owner, repo):
    rev = store.revision(owner, repo)
    if not rev:
        raise HTTPException(404, "Repository not found.")
    try:
        return rev, store.data(owner, repo, rev)
    except KeyError:
        raise HTTPException(409, "Repository changed. Reload and try again.")


def groq_ready():
    return all(os.getenv(k, "").strip() for k in ("GROQ_API_KEY", "GROQ_MODEL"))


@app.get("/api/health")
def health():
    with store.engine.connect() as connection:
        connection.exec_driver_sql("SELECT 1")
    return {"ok": True, "database": store.engine.dialect.name,
            "import_progress": "shared-v2" if store.SERVERLESS else "local"}


@app.get("/api/repos")
def list_repos(owner: Owner):
    return dict(
        repos=store.repos(owner),
        groq=groq_ready(),
        upload_mib=4 if store.SERVERLESS else 15,
        shared_progress=store.SERVERLESS,
    )


@app.get("/api/repos/{repo}")
def details(owner: Owner, repo: str, compact: bool = False):
    if compact:
        try:
            result = store.workspace(owner, repo)
        except KeyError:
            raise HTTPException(409, "Repository changed. Reload and try again.")
        if result is None:
            raise HTTPException(404, "Repository not found.")
        if result["chats"]:
            result["chats"][0] = answers.present(result["chats"][0])
        return result
    # Preserve the existing full response for older clients and API users.
    rev, d = snapshot(owner, repo)
    return dict(
        revision=rev, **store.overview_data(d),
        chats=[answers.present(c) for c in store.chats(owner, repo)],
    )


@app.get("/api/repos/{repo}/chats/{cid}")
def read_chat(owner: Owner, repo: str, cid: str):
    chat = store.chat_by_id(owner, repo, cid)
    if chat is None:
        raise HTTPException(404, "Conversation not found.")
    return answers.present(chat)


@app.get("/api/repos/{repo}/file")
def file(owner: Owner, repo: str, path: str):
    _, d = snapshot(owner, repo)
    if path not in d["files"]:
        raise HTTPException(404, "File unavailable in this version.")
    return dict(body=d["files"][path])


@app.delete("/api/repos/{repo}")
def remove(owner: Owner, repo: str):
    if repo == "demo":
        raise HTTPException(400, "The bundled example is read-only.")
    with write_lock:
        if not store.delete(owner, repo):
            raise HTTPException(404, "Repository not found.")
    return {"ok": True}


@app.delete("/api/repos/{repo}/chats/{cid}")
def delete_chat(owner: Owner, repo: str, cid: str):
    with write_lock:
        if not store.delete(owner, repo, cid):
            raise HTTPException(404, "Conversation not found.")
    return {"ok": True}


def run_import(owner, job, name, url, branch, raw, target, report=None):
    def update(message, percent):
        if job is not None:
            jobs[owner, job] = dict(message=message, percent=percent)
        if report is not None:
            report(dict(message=message, percent=percent))

    try:
        if raw is not None:
            update("Reading ZIP archive", 5)
            files = ingest.unpack(raw)
            branch = "snapshot"
        else:
            update("Downloading from GitHub", 5)
            name, branch, files = ingest.github(url, branch)
        update(f"Parsing source files ({len(files)})", 12)
        rid = target or uuid4().hex
        prev = snapshot(owner, rid)[1] if target else None
        data = build(files, prev, update)
        info = dict(
            id=rid,
            name=name,
            branch=branch,
            kind="ZIP" if raw is not None else "GitHub",
            url=url,
            count=len(files),
        )
        update("Saving repository index", 96)
        with write_lock:
            if target and not store.revision(owner, target):
                raise ValueError("The repository was removed.")
            store.save(owner, info, data)
        result = dict(repo=rid, percent=100)
    except ValueError as exc:
        result = dict(error=str(exc)[:240])
    except httpx.HTTPError:
        result = dict(
            error="GitHub download failed. Check public access and branch, or upload a ZIP."
        )
    except Exception:
        logging.exception("Import failed")
        result = dict(
            error="Import failed. Check the server log or use a smaller ZIP."
        )
    if job is not None:
        jobs[owner, job] = result
    return result


def tracked_import(owner, job, args):
    """Keep the POST alive while other requests read committed progress from SQL."""
    if not store.begin_import(owner, job):
        raise HTTPException(409, "This import ID is already in use.")
    last_write = 0.0

    def report(event):
        nonlocal last_write
        percent = event.get("percent")
        # Limit write traffic while embedding hundreds of batches. Always save
        # milestones and the terminal outcome, including errors.
        if percent is not None and 15 < percent < 96 and time.monotonic() - last_write < 0.8:
            return
        try:
            store.set_import_status(owner, job, event)
        except Exception:
            # Do not turn a saved repository into a failure on a status write.
            logging.exception("Could not persist import progress")
        last_write = time.monotonic()

    result = run_import(owner, None, *args, report=report)
    report(result)
    if "error" in result:
        raise HTTPException(400, result["error"])
    return result


async def import_events(owner, name, url, branch, raw, target):
    """Stream one import within this request, without a cross-instance job ID."""
    loop = asyncio.get_running_loop()
    events = asyncio.Queue()

    def report(event):
        loop.call_soon_threadsafe(events.put_nowait, event)

    # Downloading, parsing, embedding and writing to SQL are blocking operations.
    # Keep the event loop available to flush progress while those steps run.
    worker = loop.run_in_executor(
        None, run_import, owner, None, name, url, branch, raw, target, report
    )
    worker.add_done_callback(lambda _: events.put_nowait(None))
    while True:
        event = await events.get()
        if event is None:
            break
        yield json.dumps(event) + "\n"
    # The terminal record is authoritative, including failures after HTTP 200.
    result = await worker
    yield json.dumps(result) + "\n"


@app.post("/api/import")
def start_import(
    owner: Owner,
    url: str = Form(""),
    branch: str = Form(""),
    target: str = Form(""),
    archive: UploadFile | None = File(None),
    progress: bool = False,
    progress_id: str | None = Form(None, pattern=r"^[0-9a-f]{32}$"),
):
    raw = archive.file.read(ingest.MAX_ZIP + 1) if archive else None
    name = Path(archive.filename or "project.zip").stem[:80] if archive else ""
    if target:
        info = next(
            (i for i in store.repos(owner) if i["id"] == target and target != "demo"),
            None,
        )
        if not info:
            raise HTTPException(404, "Repository not found.")
        if (info["kind"] == "ZIP") != bool(archive):
            raise HTTPException(400, "Choose the original import format.")
        name, url, branch = info["name"], info["url"], info["branch"]
    if not archive and not url:
        raise HTTPException(400, "Choose a ZIP or enter a GitHub URL.")
    if store.SERVERLESS:
        # All indexing and persistence finish before this request returns.
        # A future request might land on an entirely different instance.
        if raw is not None and len(raw) > 4 * 1024**2:
            raise HTTPException(413, "Choose a ZIP of 4 MiB or less.")
        args = (name, url.strip() if not archive else "", branch.strip(), raw, target)
        if progress_id:
            return tracked_import(owner, progress_id, args)
        if progress:
            return StreamingResponse(
                import_events(owner, *args),
                media_type="application/x-ndjson",
                headers={"X-Accel-Buffering": "no"},
            )
        result = run_import(owner, None, *args)
        if "error" in result:
            raise HTTPException(400, result["error"])
        return result
    with queue_lock:
        active = [key for key, entry in jobs.items() if entry.get("percent", 100) < 100]
        if any(key[0] == owner for key in active):
            raise HTTPException(409, "Wait for your active import to finish.")
        if len(active) >= 8:
            raise HTTPException(503, "The import queue is full. Try again shortly.")
        while len(jobs) >= 200:
            oldest = next(k for k, v in jobs.items() if v.get("percent", 100) >= 100)
            jobs.pop(oldest)
        job = uuid4().hex
        jobs[owner, job] = dict(message="Queued", percent=0)
    pool.submit(
        run_import,
        owner,
        job,
        name,
        url.strip() if not archive else "",
        branch.strip(),
        raw,
        target,
    )
    return dict(id=job)


@app.get("/api/jobs/{job}")
def status(owner: Owner, job: str):
    result = store.import_status(owner, job) if store.SERVERLESS else jobs.get((owner, job))
    if result is None:
        raise HTTPException(404, "Job not found.")
    return result


class Query(BaseModel):
    question: str = Field(min_length=1, max_length=1600)
    scope: str | None = None
    chat: str | None = None
    mode: Literal["local", "groq"] = Field(
        default_factory=lambda: "groq" if groq_ready() else "local"
    )


@app.post("/api/repos/{repo}/search")
def search(owner: Owner, repo: str, query: Query):
    rev, _ = snapshot(owner, repo)
    return store.index(owner, repo, rev).search(query.question, 12, query.scope)


def generate(history, query, sources, report=None):
    key, model = os.getenv("GROQ_API_KEY"), os.getenv("GROQ_MODEL")
    if not key or not model:
        raise HTTPException(400, "Configure GROQ_API_KEY and GROQ_MODEL in .env first.")
    context = "\n\n".join(
        f"[{i}] {c['path']} lines {c['start']}-{c['end']}\n{c['body']}"
        for i, c in enumerate(sources, 1)
    )
    if report is not None:
        # Send the verified dependency list and source locations rather than
        # entire manifests, which can contain unrelated configuration.
        locations = "\n".join(
            f"[{i}] {s['path']} lines {s['start']}-{s['end']}"
            for i, s in enumerate(sources, 1)
        )
        context = (
            "Local analysis of indexed files:\n" + report[:4200] + "\n" + locations
        )
    table = answers.table_for(query.question, report)
    instruction = answers.SYSTEM
    if table:
        instruction += (
            " The interface already displays the verified technology table. "
            "Write just one brief sentence summarizing the main stack, under 30 words. "
            "Do not list each dependency again. Never infer a server runtime or active database from filenames."
        )
    messages = [dict(role="system", content=instruction)]
    for turn in history[-3:]:
        messages.extend(
            [
                dict(role="user", content=turn["question"]),
                dict(
                    role="assistant",
                    content=answers.normalize(turn["answer"], turn.get("sources", []))[
                        :1200
                    ],
                ),
            ]
        )
    messages.append(
        dict(role="user", content=f"Sources:\n{context}\n\nQuestion: {query.question}")
    )
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": "Bearer " + key},
            timeout=45,
            json=dict(model=model, messages=messages, temperature=0.1, max_tokens=850),
        )
        response.raise_for_status()
        result = response.json()["choices"][0]["message"]["content"]
        if not isinstance(result, str) or not result.strip():
            raise ValueError()
        return answers.render_generated(result, sources, table)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(
            502,
            "Groq could not answer. Check the API key, model, network and quota or switch to local search.",
        )


@app.post("/api/repos/{repo}/ask")
def ask(owner: Owner, repo: str, query: Query):
    rev, d = snapshot(owner, repo)
    if not query.question.strip() or query.scope and query.scope not in d["files"]:
        raise HTTPException(400, "Check the question and selected file.")
    chat = store.chat_by_id(owner, repo, query.chat)
    if query.chat is not None and not chat:
        raise HTTPException(404, "Conversation not found.")
    if not chat:
        chat = dict(id=uuid4().hex, title=query.question[:65], turns=[])
    turns = chat["turns"]
    q = query.question
    import re

    if (
        turns
        and not re.search(r"\bthis (project|repo|app|codebase)\b", q, re.I)
        and re.search(r"\b(it|that|those|they|there|this|its|them|these)\b", q, re.I)
    ):
        q += " " + turns[-1]["question"][:160]
    if query.mode == "groq" and not groq_ready():
        raise HTTPException(400, "Configure GROQ_API_KEY and GROQ_MODEL in .env first.")
    report = overview(query.question, d["files"], query.scope)
    if report is not None:
        answer, sources = report
    else:
        sources = store.index(owner, repo, rev).search(
            q, 5, query.scope, enhanced=query.mode != "groq"
        )
        if query.mode != "groq" and not query.scope:
            sources = [s for s in sources if s["score"] >= 0.18]
    remote = query.mode == "groq" and bool(sources)
    flow = None
    if (
        report is None
        and not remote
        and sources
        and not query.scope
        and re.search(r"\b(flow|steps|explain|work|works|calls|trace)\b", q, re.I)
    ):
        flow, sources = call_trace(sources, d)
    if flow:
        answer = "These are the direct calls I could match to definitions, in source order. Branches and runtime behavior may change which calls execute."
    elif remote:
        answer = generate(turns, query, sources, report[0] if report else None)
    elif report is None:
        answer = local_answer(sources, q)
    turns.append(
        dict(
            question=query.question,
            answer=answer,
            sources=sources,
            flow=flow,
            revision=rev,
            mode="Groq"
            if remote
            else (
                "Project analysis"
                if report is not None
                else ("No matching code" if not sources else "Local search")
            ),
            scope=query.scope,
        )
    )
    with write_lock:
        if store.revision(owner, repo) != rev:
            raise HTTPException(409, "Repository changed. Please ask again.")
        store.write_chat(owner, repo, chat, time.time())
    return answers.present(chat)


if (ROOT / "web/dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web/dist", html=True), name="frontend")
