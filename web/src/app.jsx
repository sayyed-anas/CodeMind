import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import Answer from "./Answer.jsx";
import {
  LogOut,
  Plus,
  Search,
  MessageSquare,
  Network,
  BookOpen,
  ChevronDown,
  ChevronRight,
  ChevronsUpDown,
  Settings,
  PanelLeft,
  PanelRight,
  GitBranch,
  Download,
  ArrowUp,
  ArrowRight,
  Folder,
  FolderOpen,
  FileCode2,
  Check,
  X,
  Copy,
  Database,
  CreditCard,
  ShoppingCart,
  Globe,
  RefreshCw,
  Trash2,
  Maximize2,
  AtSign,
  ChevronUp,
  Box,
  UploadCloud,
  Braces,
  Layers3,
  Cpu,
  Cloud,
  ChevronsDownUp,
  LoaderCircle,
  CodeXml,
  File,
  Import,
  Github,
} from "lucide-react";
import hljs from "highlight.js/lib/core";
import js from "highlight.js/lib/languages/javascript";
import ts from "highlight.js/lib/languages/typescript";
import py from "highlight.js/lib/languages/python";
import java from "highlight.js/lib/languages/java";
import json from "highlight.js/lib/languages/json";
import "highlight.js/styles/github.css";
import "@fontsource-variable/inter";
import "@fontsource/jetbrains-mono/400.css";
import "./styles.css";
import Access, { requestHeaders, sessionExpired } from "./Access.jsx";
Object.entries({ js, ts, py, json, java, jsx: js, tsx: ts }).forEach(([k, v]) =>
  hljs.registerLanguage(k, v),
);

const base = (p) => p.split("/").pop(),
  ext = (p) => p.split(".").pop().toLowerCase();
const labels = {
  ts: "TypeScript",
  tsx: "TypeScript",
  js: "JavaScript",
  jsx: "JavaScript",
  py: "Python",
  java: "Java",
  md: "Markdown",
  json: "JSON",
  css: "CSS",
  html: "HTML",
  rs: "Rust",
  go: "Go",
};
const colors = {
  TypeScript: "#387bdc",
  JavaScript: "#e5b839",
  Python: "#3a76a9",
  JSON: "#edab37",
  Markdown: "#8f79e8",
  CSS: "#9a62dc",
  HTML: "#ec6746",
};
const modes = {
  chat: "Chat",
  search: "Code search",
  graph: "Architecture",
  docs: "Documentation",
};
const steps = [Globe, ShoppingCart, CreditCard, Database];
const mark = <img className="mark" src="/mark.svg" alt="" />;
// A network read can contain part of one record or several complete records.
// Only a saved repository ID counts as success, even if the HTTP status is 200.
async function readImport(response, onProgress) {
  const interrupted =
    "Import connection interrupted. Check the repository list before retrying.";
  if (!response.body) throw Error(interrupted);
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  try {
    while (true) {
      const { done, value } = await reader.read().catch(() => {
        throw Error(interrupted);
      });
      pending += decoder.decode(value, { stream: !done });
      const lines = pending.split("\n");
      pending = done ? "" : lines.pop();
      for (const line of lines) {
        if (!line.trim()) continue;
        let event;
        try {
          event = JSON.parse(line);
        } catch {
          throw Error(interrupted);
        }
        if (event.error) throw Error(event.error);
        if (event.repo) return event;
        if (Number.isFinite(event.percent) && event.message) onProgress(event);
      }
      if (done) throw Error(interrupted);
    }
  } finally {
    reader.releaseLock();
  }
}
async function api(path, data, method, signal, onProgress) {
  const res = await fetch("/api" + path, {
    method: method || (data ? "POST" : "GET"),
    cache: "no-store",
    signal,
    credentials: "same-origin",
    headers: requestHeaders(),
    ...(data instanceof FormData
      ? { body: data }
      : data
        ? {
            headers: {
              ...requestHeaders(),
              "Content-Type": "application/json",
            },
            body: JSON.stringify(data),
          }
        : {}),
  });
  sessionExpired(res);
  if (
    onProgress &&
    res.ok &&
    res.headers.get("content-type")?.includes("application/x-ndjson")
  ) {
    return readImport(res, onProgress);
  }
  const obj = await res
    .json()
    .catch(() => ({ detail: "Unexpected server response" }));
  if (!res.ok) {
    const error = Error(
      typeof obj.detail === "string"
        ? obj.detail
        : "Check your input and try again.",
    );
    error.status = res.status;
    throw error;
  }
  return obj;
}
function download(name, text) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type: "text/markdown" }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}
function Glyph({ path }) {
  const x = ext(path);
  return ["ts", "tsx", "js", "jsx", "py", "go"].includes(x) ? (
    <span className={"glyph " + x}>{x.slice(0, 2).toUpperCase()}</span>
  ) : x === "json" ? (
    <Braces size={16} color="#d39912" />
  ) : x === "md" ? (
    <BookOpen size={16} color="#437bd9" />
  ) : (
    <FileCode2 size={16} color="#7686a0" />
  );
}
function Cite({ source: s, open, full }) {
  return (
    <button className="cite" title={s.path} onClick={() => open(s)}>
      <Glyph path={s.path} />
      {full ? s.path : base(s.path)}
      <span>
        :{s.start}
        {s.end !== s.start && "–" + s.end}
      </span>
    </button>
  );
}
function Modal({ title, close, children, wide = false }) {
  return (
    <div
      className="shade"
      onMouseDown={(e) => e.target === e.currentTarget && close()}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={"dialog " + (wide ? "wide" : "")}
      >
        <div className="bar">
          <h2>{title}</h2>
          <button className="icon" title="Close" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}
function Flow({ turn, open, expand }) {
  return (
    <div className="flow">
      {expand && (
        <button
          className="enlarge icon"
          title="Expand diagram"
          onClick={expand}
        >
          <Maximize2 />
        </button>
      )}
      <div className="nodes">
        {turn.flow.map(([label], i) => {
          const Icon =
            turn.mode === "Example"
              ? steps[i]
              : [CodeXml, Box, Layers3, FileCode2][i];
          return (
            <React.Fragment key={label}>
              {i > 0 && (
                <div className="arrow">
                  <i />
                  <ChevronRight />
                </div>
              )}
              <button
                className={"node node" + i}
                onClick={() => open(turn.sources[i])}
              >
                <Icon />
                {label}
              </button>
            </React.Fragment>
          );
        })}
      </div>
    </div>
  );
}
const Turn = React.memo(function Turn({
  turn: t,
  open,
  modal,
  copy,
  initials,
}) {
  const [show, setShow] = useState(!t.flow && t.mode !== "Groq");
  const go = (s) => open({ ...s, revision: t.revision });
  return (
    <article>
      <div className="question">
        <div>
          {t.question}
          {t.scope && <small>{t.scope}</small>}
        </div>
        <span className="avatar">{initials}</span>
      </div>
      <div className="byline">
        {mark}
        <b>CodeMind</b>
        <span className="tag">{t.mode}</span>
      </div>
      <Answer text={t.answer} sources={t.sources} open={go} />
      {t.flow && (
        <>
          <Flow
            turn={t}
            open={go}
            expand={() => modal({ type: "flow", turn: t })}
          />
          <div className="steps">
            {t.flow.map(([label, title, desc], i) => (
              <div className="step" key={i}>
                <span className="count">{i + 1}</span>
                <div>
                  <div className="steptitle">
                    <b>{title}</b>
                    <Cite source={t.sources[i]} open={go} />
                  </div>
                  <p>{desc}</p>
                </div>
              </div>
            ))}
          </div>
        </>
      )}
      <div className="tools">
        {t.sources.length > 0 && (
          <button aria-expanded={show} onClick={() => setShow(!show)}>
            <Layers3 />
            {t.sources.length} {t.sources.length === 1 ? "source" : "sources"}{" "}
            {show ? <ChevronUp /> : <ChevronDown />}
          </button>
        )}
        <button title="Copy answer" onClick={() => copy(answerText(t))}>
          <Copy />
        </button>
      </div>
      {show && (
        <div className="cites">
          {t.sources.map((s, i) => (
            <div key={i}>
              <small>[{i + 1}]</small>
              <Cite source={s} open={go} full />
            </div>
          ))}
        </div>
      )}
    </article>
  );
});

// Render the newest exchanges first. Only mount older Markdown on request.
// Keep the complete conversation available for export and follow-up questions.
function Transcript({ chat, open, modal, copy, initials }) {
  const [visible, setVisible] = useState(3);
  const start = Math.max(0, chat.turns.length - visible);
  return (
    <>
      {start > 0 && (
        <button className="secondary" onClick={() => setVisible((n) => n + 10)}>
          Show earlier messages ({start})
        </button>
      )}
      {chat.turns.slice(start).map((t, i) => (
        <Turn key={start + i} turn={t} {...{ open, modal, copy, initials }} />
      ))}
    </>
  );
}
function answerText(t) {
  return [
    t.answer,
    ...(t.flow || []).map((x, i) => i + 1 + ". " + x[1] + " — " + x[2]),
    ...t.sources.map(
      (s, i) =>
        "[" +
        (i + 1) +
        "] " +
        s.path +
        ":" +
        s.start +
        (s.end === s.start ? "" : "-" + s.end),
    ),
  ].join("\n\n");
}
function tree(paths) {
  const root = Object.create(null);
  paths.forEach((path) => {
    let dir = root,
      parts = path.split("/");
    parts.forEach((key, i) => {
      if (i === parts.length - 1) {
        dir[key] = path;
      } else {
        dir = dir[key] ??= Object.create(null);
      }
    });
  });
  return root;
}
function Tree({ dir, d = 0, parent = "", open, closed, toggle, active }) {
  return Object.entries(dir)
    .sort(
      ([a, x], [b, y]) =>
        Number(typeof x === "string") - Number(typeof y === "string") ||
        a.localeCompare(b),
    )
    .map(([key, val]) => {
      const folder = typeof val !== "string",
        id = parent + key,
        shut = closed.has(id);
      const F = shut ? Folder : FolderOpen,
        C = shut ? ChevronRight : ChevronDown;
      return (
        <React.Fragment key={key}>
          <button
            className={"entry " + (active?.includes(val) ? "linked" : "")}
            style={{ paddingLeft: 11 + d * 15 + (folder ? 0 : 18) }}
            onClick={() => (folder ? toggle(id) : open({ path: val }))}
          >
            {folder ? (
              <>
                <C className="chev" />
                <F fill="#dbe8ff" color="#6998ec" />
              </>
            ) : (
              <Glyph path={val} />
            )}
            <span className="truncate">{key}</span>
            {active?.includes(val) && <i />}
          </button>
          {folder && !shut && (
            <Tree
              {...{
                dir: val,
                d: d + 1,
                parent: id + "/",
                open,
                closed,
                toggle,
                active,
              }}
            />
          )}
        </React.Fragment>
      );
    });
}
function Breakdown({ files }) {
  const counts = {};
  Object.entries(files).forEach(([p, bytes]) => {
    const l = labels[ext(p)] || "Other";
    counts[l] = (counts[l] || 0) + bytes;
  });
  const total = Object.values(counts).reduce((a, b) => a + b, 0),
    sorted = Object.entries(counts).sort((a, b) => b[1] - a[1]);
  return (
    <div className="breakdown">
      <div className="row justify-between">
        <b>Languages</b>
        <small>{Object.keys(files).length} files</small>
      </div>
      <div className="meter">
        {sorted.map(([l, n]) => (
          <i
            key={l}
            style={{
              width: (n / total) * 100 + "%",
              background: colors[l] || "#90a1b8",
            }}
          />
        ))}
      </div>
      {sorted.slice(0, 5).map(([l, n]) => (
        <div key={l} className="lang">
          <i style={{ background: colors[l] || "#90a1b8" }} />
          {l}
          <small>{((100 * n) / total).toFixed(1)}%</small>
        </div>
      ))}
    </div>
  );
}
const Explorer = React.memo(function Explorer({ files, open, active, close }) {
  const [filter, setFilter] = useState(""),
    [closed, setClosed] = useState(() =>
      Object.keys(files).length > 120
        ? new Set(
            Object.keys(files)
              .filter((p) => p.includes("/"))
              .map((p) => p.split("/")[0]),
          )
        : new Set(["tests", "src/types", "src/utils"]),
    );
  const dir = tree(
    Object.keys(files).filter((p) =>
      p.toLowerCase().includes(filter.toLowerCase()),
    ),
  );
  function toggle(id) {
    let c = new Set(closed);
    c.has(id) ? c.delete(id) : c.add(id);
    setClosed(c);
  }
  return (
    <aside className="explorer">
      <div className="row justify-between">
        <h3>File explorer</h3>
        <button
          className="icon"
          title="Collapse or expand folders"
          onClick={() =>
            setClosed(
              closed.has(
                Object.keys(dir).find((k) => typeof dir[k] !== "string"),
              )
                ? new Set()
                : new Set(Object.keys(dir)),
            )
          }
        >
          <ChevronsDownUp />
        </button>
        <button className="icon mobile" title="Close files" onClick={close}>
          <X />
        </button>
      </div>
      <label className="input slim">
        <Search />
        <input
          placeholder="Find a file…"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value);
            setClosed(new Set());
          }}
        />
      </label>
      <div className="tree">
        {Object.keys(dir).length ? (
          <Tree {...{ dir, open, closed, toggle, active }} />
        ) : (
          <small>No matching files</small>
        )}
      </div>
      <Breakdown files={files} />
    </aside>
  );
});
function Viewer({ file: f, close, copy, focus }) {
  const ref = useRef(null);
  useEffect(() => {
    ref.current?.scrollIntoView({ block: "center" });
  }, [f]);
  const language = ext(f.path);
  return (
    <Modal wide title={f.path} close={close}>
      <div className="viewerbar">
        <Glyph path={f.path} />
        {f.stale
          ? "Saved citation · previous version"
          : labels[language] || language}
        {f.start && " · Lines " + f.start + "–" + f.end}
        <span className="grow" />
        {!f.stale && (
          <button onClick={focus}>
            <AtSign />
            Ask about file
          </button>
        )}
        <button title="Copy code" onClick={() => copy(f.body)}>
          <Copy />
        </button>
      </div>
      <div className="code">
        {f.body.split("\n").map((line, i) => {
          const n = i + (f.stale ? f.start : 1);
          return (
            <div
              className={n >= f.start && n <= f.end ? "selected" : ""}
              ref={n === f.start ? ref : null}
              key={i}
            >
              <span>{n}</span>
              {hljs.getLanguage(language) && line.length < 3000 ? (
                <code
                  dangerouslySetInnerHTML={{
                    __html: hljs.highlight(line, { language }).value,
                  }}
                />
              ) : (
                <code>{line}</code>
              )}
            </div>
          );
        })}
      </div>
    </Modal>
  );
}
function ImportProgress({ job }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const start = Date.now();
    const timer = setInterval(
      () => setSeconds(Math.floor((Date.now() - start) / 1000)),
      1000,
    );
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="import-progress">
      <div className="row justify-between" role="status">
        <b>{job.message}</b>
        {job.percent != null && <strong>{job.percent}%</strong>}
      </div>
      <progress
        aria-label="Repository import"
        max="100"
        value={job.percent ?? undefined}
      />
      <small>{seconds}s elapsed · Keep this window open</small>
    </div>
  );
}
// A serverless function can buffer a streamed response. Keep the actual work
// on one POST, and use separate authenticated reads for the progress display.
async function trackedImport(data, update, signal) {
  const job = Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
  data.set("progress_id", job);
  const path = "/jobs/" + job;
  let timer;
  let stopped = false;
  let lastPercent = 0;
  const poller = new AbortController();
  const stop = () => {
    stopped = true;
    clearTimeout(timer);
    poller.abort();
  };
  signal.addEventListener("abort", stop, { once: true });
  const check = async () => {
    if (stopped) return;
    try {
      const event = await api(path, null, "GET", poller.signal);
      if (stopped) return;
      if (event.repo) {
        update({ message: "Index saved. Opening repository…", percent: 100 });
        return;
      }
      if (event.error) return;
      if (event.message && event.percent >= lastPercent) {
        lastPercent = event.percent;
        update(event);
      }
    } catch (error) {
      // The POST may still be uploading or waiting for a cold start.
      // Missing or delayed progress must never restart the import.
      if (stopped || [401, 403].includes(error.status)) return;
    }
    if (!stopped) timer = setTimeout(check, 900);
  };
  timer = setTimeout(check, 400);
  try {
    return await api("/import", data, "POST", signal);
  } catch (error) {
    if (signal.aborted || (error.status && error.status < 500)) throw error;
    // If the response was lost after commit, recover the same repository.
    const final = await api(path, null, "GET", signal).catch(() => null);
    if (final?.repo) return final;
    if (final?.error) throw Error(final.error);
    throw Error(
      "Import connection interrupted. Refresh the repository list before retrying.",
    );
  } finally {
    stop();
    signal.removeEventListener("abort", stop);
  }
}
function Importer({ close, done, target, uploadMiB, sharedProgress }) {
  const request = useRef(null);
  useEffect(() => () => request.current?.abort(), []);
  const [zip, setZip] = useState(target?.kind === "ZIP"),
    [job, setJob] = useState(null),
    [error, fail] = useState("");
  async function submit(e) {
    e.preventDefault();
    if (job) return;
    const controller = new AbortController();
    request.current = controller;
    const { signal } = controller;
    fail("");
    const finish = async (id) => {
      setJob({ message: "Index saved. Opening repository…", percent: 100 });
      await done(id);
    };
    try {
      const data = new FormData(e.currentTarget);
      if (target) data.set("target", target.id);
      if (zip && data.get("archive").size > uploadMiB * 1024 * 1024)
        throw Error("Choose a ZIP of " + uploadMiB + " MiB or less.");
      setJob({
        message: zip ? "Uploading ZIP…" : "Starting GitHub import…",
        percent: null,
      });
      const { id, repo } = sharedProgress
        ? await trackedImport(data, setJob, signal)
        : await api("/import?progress=true", data, "POST", signal, setJob);
      if (signal.aborted) return;
      if (repo) {
        await finish(repo);
        return;
      }
      if (!id)
        throw Error(
          "No import result received. Check the repository list before retrying.",
        );
      while (true) {
        const info = await api("/jobs/" + id, null, "GET", signal);
        if (signal.aborted) return;
        if (info.error) throw Error(info.error);
        if (info.repo) {
          await finish(info.repo);
          return;
        }
        setJob(info);
        await new Promise((r) => setTimeout(r, 550));
      }
    } catch (e) {
      if (signal.aborted) return;
      setJob(null);
      fail(e.message);
    }
  }
  return (
    <Modal
      title={target ? "Refresh " + target.name : "Import repository"}
      close={close}
    >
      <form className="form" onSubmit={submit}>
        {job && <ImportProgress job={job} />}
        {!target && (
          <div className="tabs">
            <button
              type="button"
              disabled={!!job}
              className={!zip ? "on" : ""}
              onClick={() => setZip(false)}
            >
              <Github />
              GitHub
            </button>
            <button
              type="button"
              disabled={!!job}
              className={zip ? "on" : ""}
              onClick={() => setZip(true)}
            >
              <UploadCloud />
              Upload ZIP
            </button>
          </div>
        )}
        {zip ? (
          <label className="drop">
            <UploadCloud />
            Select a source ZIP
            <input
              required
              type="file"
              name="archive"
              accept=".zip"
              disabled={!!job}
            />
          </label>
        ) : target ? (
          <p>
            Fetch {target.branch} from {target.url} and reindex changed files.
          </p>
        ) : (
          <>
            <label>
              Public GitHub URL
              <input
                required
                type="url"
                disabled={!!job}
                name="url"
                placeholder="https://github.com/owner/project"
              />
            </label>
            <label>
              Branch (optional)
              <input
                name="branch"
                placeholder="Default branch"
                disabled={!!job}
              />
            </label>
          </>
        )}
        <small>
          ZIP uploads up to {uploadMiB} MiB. Up to 350 files and 2 MiB of
          source. Remove secrets before importing. If configured, Groq is the
          default for chat. Choose Local search before asking about private
          code.
        </small>
        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}
        <button className="primary" disabled={!!job}>
          {job ? <LoaderCircle className="animate-spin" /> : <Import />}
          {job
            ? job.percent == null
              ? "Starting import…"
              : job.percent === 100
                ? "Opening repository…"
                : "Importing · " + job.percent + "%"
            : target
              ? "Refresh index"
              : "Import and index"}
        </button>
      </form>
    </Modal>
  );
}
function SearchView({ url, open, notify }) {
  const [results, setResults] = useState(null),
    [q, set] = useState(""),
    [busy, setBusy] = useState(false);
  async function run(e) {
    e.preventDefault();
    if (!q.trim()) return;
    setBusy(true);
    try {
      setResults(await api(url + "/search", { question: q }));
    } catch (e) {
      notify(e.message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <h1>Code search</h1>
      <p>Search for a symbol, a phrase or a concept across the repository.</p>
      <form className="input" onSubmit={run}>
        <Search />
        <input
          autoFocus
          value={q}
          maxLength={1600}
          onChange={(e) => set(e.target.value)}
          placeholder="Search by name or meaning…"
        />
        <button type="submit" title="Search">
          {busy ? <LoaderCircle className="animate-spin" /> : <ArrowRight />}
        </button>
      </form>
      {results?.length === 0 && <p>No matches. Try a different phrase.</p>}
      {results?.map((r, i) => (
        <button className="result" key={i} onClick={() => open(r)}>
          <span className="row">
            <Glyph path={r.path} />
            {r.path} · L{r.start}–{r.end}
          </span>
          <pre>{r.body.slice(0, 320)}</pre>
        </button>
      ))}
    </>
  );
}
function Graph({ data, open }) {
  const [selected, choose] = useState("");
  const edges = data.edges,
    sources = [...new Set(edges.map((e) => e[0]))];
  const path =
    selected ||
    sources.sort(
      (a, b) =>
        edges.filter((x) => x[0] === b).length -
        edges.filter((x) => x[0] === a).length,
    )[0];
  const next = edges.filter((e) => e[0] === path).map((e) => e[1]),
    prev = edges.filter((e) => e[1] === path).map((e) => e[0]);
  function group(title, items) {
    return (
      <div className="group">
        <small>{title}</small>
        {items.map((p) => (
          <button className="graphbox" key={p} onClick={() => choose(p)}>
            <Glyph path={p} />
            {p}
          </button>
        ))}
        {!items.length && <small>None detected</small>}
      </div>
    );
  }
  return (
    <>
      <h1>Architecture</h1>
      <p>
        {edges.length} local import links across{" "}
        {Object.keys(data.files).length} files. Select a related file to follow
        its dependencies.
      </p>
      {edges.length ? (
        <>
          <select
            className="input"
            value={path}
            onChange={(e) => choose(e.target.value)}
          >
            {[...new Set(edges.flat())].sort().map((p) => (
              <option key={p}>{p}</option>
            ))}
          </select>
          <div className="graph">
            {group("Imported by", prev)}
            <ArrowRight />
            <button
              className="graphbox selected"
              onClick={() => open({ path })}
            >
              <FileCode2 />
              {path}
            </button>
            <ArrowRight />
            {group("Imports", next)}
          </div>
        </>
      ) : (
        <div className="notice">
          No local import links detected. This view resolves static relative
          JS/TS and common Python imports.
        </div>
      )}
      <h3>Repository structure</h3>
      {[
        ...new Set(
          Object.keys(data.files).map((p) =>
            p.includes("/") ? p.slice(0, p.lastIndexOf("/")) : ".",
          ),
        ),
      ]
        .sort()
        .map((folder) => (
          <div className="folder" key={folder}>
            <Folder />
            {folder}
            <small>
              {
                Object.keys(data.files).filter(
                  (p) =>
                    (p.includes("/") ? p.slice(0, p.lastIndexOf("/")) : ".") ===
                    folder,
                ).length
              }{" "}
              files
            </small>
          </div>
        ))}
    </>
  );
}
function docText(repo, data) {
  return (
    "# " +
    repo.name +
    "\n\n" +
    repo.branch +
    " · " +
    Object.keys(data.files).length +
    " files · " +
    data.chunks +
    " indexed chunks\n\n" +
    Object.keys(data.files)
      .sort()
      .map(
        (p) =>
          "## " +
          p +
          "\n\n" +
          data.symbols
            .filter((s) => s.path === p)
            .map(
              (s) =>
                "- " + s.symbol + " (lines " + s.start + "–" + s.end + ")\n",
            )
            .join("") +
          data.edges
            .filter((e) => e[0] === p)
            .map((e) => "- Imports " + e[1] + "\n")
            .join(""),
      )
      .join("\n")
  );
}
function Docs({ repo, data, open }) {
  return (
    <>
      <h1>Documentation</h1>
      <p>
        Generated from {data.symbols.length} symbols and {data.edges.length}{" "}
        local imports in {repo.name}.
      </p>
      <button
        className="secondary"
        onClick={() => download(repo.name + ".md", docText(repo, data))}
      >
        <Download />
        Download Markdown
      </button>
      {Object.keys(data.files)
        .sort()
        .map((p) => (
          <div className="doc" key={p}>
            <button className="row" onClick={() => open({ path: p })}>
              <Glyph path={p} />
              <b>{p}</b>
            </button>
            {data.symbols
              .filter((s) => s.path === p)
              .map((s, i) => (
                <button key={i} onClick={() => open(s)}>
                  {s.symbol}{" "}
                  <small>
                    L{s.start}–{s.end}
                  </small>
                </button>
              ))}
            {data.edges.some((e) => e[0] === p) && (
              <small>
                Imports{" "}
                {data.edges
                  .filter((e) => e[0] === p)
                  .map((e) => e[1])
                  .join(", ")}
              </small>
            )}
          </div>
        ))}
    </>
  );
}
function App({ user, logout }) {
  const initials = user.username.slice(0, 2).toUpperCase();
  const [list, setList] = useState([]),
    [repo, pick] = useState(null),
    [data, setData] = useState(null),
    [uploadMiB, setUploadMiB] = useState(4),
    [sharedProgress, setSharedProgress] = useState(false),
    [groq, setGroq] = useState(false);
  const [view, setView] = useState("chat"),
    [chatId, select] = useState(null),
    [dialog, modal] = useState(null),
    [menu, popup] = useState("");
  const [left, setLeft] = useState(innerWidth > 760),
    [right, setRight] = useState(innerWidth >= 1130);
  const [q, setQ] = useState(""),
    [scope, focus] = useState(""),
    [mode, setMode] = useState("local"),
    [pending, setPending] = useState(""),
    [toast, setToast] = useState("");
  const defaultMode = useRef("local");
  // Keep recent repository details only in this signed-in component.
  const recent = useRef(new Map());
  const repoRequest = useRef(null);
  const warmups = useRef(new Map());
  const hoverTimer = useRef(null);
  const activeRequest = useRef(null);
  const modifying = useRef(new Set());
  const [opening, setOpening] = useState(null);
  const [chatError, setChatError] = useState("");
  const [retryChat, setRetryChat] = useState(0);
  const navVersion = useRef(0),
    area = useRef(null),
    scroll = useRef(null),
    timer = useRef(null),
    seq = useRef(0);
  const url = "/repos/" + repo?.id,
    chat = data?.chats.find((c) => c.id === chatId);
  const notify = (msg) => {
    setToast(msg);
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setToast(""), 4100);
  };
  function close() {
    modal(null);
    popup("");
  }
  function navigate(page, id = null) {
    navVersion.current++;
    setView(page);
    select(id);
    setQ("");
    focus("");
    close();
    if (innerWidth <= 760) setLeft(false);
    if (innerWidth < 1130) setRight(false);
    setTimeout(() => {
      if (scroll.current) scroll.current.scrollTop = 0;
      if (page === "chat" && !id) area.current?.focus();
    }, 10);
  }
  function newChat() {
    setMode(defaultMode.current);
    navigate("chat");
  }
  function remember(id, details) {
    const cache = recent.current;
    cache.delete(id);
    // Keep at most one complete conversation per cached repository.
    const chats = details.chats.map((c, i) =>
      i ? { id: c.id, title: c.title } : c,
    );
    cache.set(id, { details: { ...details, chats }, at: Date.now() });
    if (cache.size > 6) cache.delete(cache.keys().next().value);
  }

  function stopWarmups() {
    clearTimeout(hoverTimer.current);
    for (const w of warmups.current.values()) w.controller.abort();
    warmups.current.clear();
  }
  function fetchOverview(id, signal) {
    return api(
      "/repos/" + encodeURIComponent(id) + "?compact=true",
      null,
      "GET",
      signal,
    );
  }
  // Speculate only within the current account. If a click arrives during a
  // warmup, it consumes that exact promise instead of issuing another request.
  function warm(id) {
    if (
      navigator.connection?.saveData ||
      document.hidden ||
      modifying.current.has(id) ||
      activeRequest.current === id ||
      warmups.current.has(id) ||
      warmups.current.size >= 2 ||
      recent.current.has(id)
    )
      return;
    const controller = new AbortController();
    const entry = { controller };
    warmups.current.set(id, entry);
    entry.promise = fetchOverview(id, controller.signal)
      .then((details) => {
        if (controller.signal.aborted) return null;
        if (warmups.current.get(id) === entry) remember(id, details);
        return details;
      })
      .catch(() => null)
      .finally(() => {
        if (warmups.current.get(id) === entry) warmups.current.delete(id);
      });
    return entry.promise;
  }
  function anticipate(id) {
    clearTimeout(hoverTimer.current);
    if (id !== repo?.id) hoverTimer.current = setTimeout(() => warm(id), 110);
  }
  function beginMutation(id) {
    repoRequest.current?.abort();
    stopWarmups();
    recent.current.delete(id);
    modifying.current.add(id);
  }

  async function load(id, sidebar = false) {
    popup("");
    clearTimeout(hoverTimer.current);
    if (sidebar && !opening && id === repo?.id) return;
    repoRequest.current?.abort();
    const controller = new AbortController();
    repoRequest.current = controller;
    const { signal } = controller;
    const ticket = ++seq.current;
    const obsolete = () => signal.aborted || ticket !== seq.current;
    setPending("");
    let chosen = sidebar && list.find((r) => r.id === id);
    let displayed = false;
    const display = (details) => {
      setData(details);
      setOpening(null);
      pick(chosen);
      sessionStorage.setItem("cm.repo." + user.id, chosen.id);
      setMode(defaultMode.current);
      navigate("chat", details.chats[0]?.id);
      displayed = true;
    };
    try {
      // Only startup, import, refresh or deletion need a fresh repo list.
      if (!chosen) {
        stopWarmups();
        const all = await api("/repos", null, "GET", signal);
        if (obsolete()) return;
        chosen = all.repos.find((r) => r.id === id) || all.repos[0];
        if (!chosen) throw Error("No repositories available.");
        setList(all.repos);
        setGroq(all.groq);
        setUploadMiB(all.upload_mib || 4);
        setSharedProgress(all.shared_progress === true);
        defaultMode.current = all.groq ? "groq" : "local";
        const valid = new Set(all.repos.map((r) => r.id));
        for (const key of recent.current.keys()) {
          if (!valid.has(key) || key === chosen.id) recent.current.delete(key);
        }
      }
      activeRequest.current = chosen.id;
      const cache = recent.current;
      const cached = cache.get(chosen.id);
      const age = cached ? Date.now() - cached.at : Infinity;
      if (cached && age < 10 * 60_000) {
        // Moving the entry keeps it hot without extending its freshness.
        cache.delete(chosen.id);
        cache.set(chosen.id, cached);
        display(cached.details);
        if (age < 30_000) return;
      } else {
        recent.current.delete(chosen.id);
        setOpening(chosen);
        close();
      }
      const navigation = navVersion.current;
      const warmup = warmups.current.get(chosen.id);
      let details;
      if (warmup) {
        warmups.current.delete(chosen.id);
        signal.addEventListener("abort", () => warmup.controller.abort(), {
          once: true,
        });
        details = await warmup.promise;
        if (obsolete()) return;
      }
      if (!details) details = await fetchOverview(chosen.id, signal);
      if (obsolete()) return;
      remember(chosen.id, details);
      if (!displayed) display(details);
      else if (navigation === navVersion.current) {
        // Revalidate without resetting the composer or changing the active view.
        setData(details);
        select((old) => (details.chats.some((c) => c.id === old) ? old : null));
        if (cached.details.revision !== details.revision) focus("");
      }
    } catch (e) {
      if (obsolete()) return;
      setOpening(null);
      if (sidebar && e.status === 404) {
        recent.current.delete(id);
        return load("demo");
      }
      notify(e.message);
    } finally {
      if (ticket === seq.current) activeRequest.current = null;
    }
  }
  useEffect(() => {
    load(sessionStorage.getItem("cm.repo." + user.id));
    return () => {
      seq.current++;
      repoRequest.current?.abort();
      stopWarmups();
      recent.current.clear();
      clearTimeout(timer.current);
    };
  }, []);

  // Start only after the first workspace has painted. Keep background work
  // bounded and sequential, even if the account has hundreds of repositories.
  const ready = !!data;
  useEffect(() => {
    if (!ready || list.length < 2) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      const candidates = list.filter(
        (r) => r.id !== repo?.id && r.id !== "demo",
      );
      if (repo?.id !== "demo" && list.some((r) => r.id === "demo"))
        candidates.push({ id: "demo" });
      for (const r of candidates.slice(0, 2)) {
        if (cancelled || document.hidden) break;
        await warm(r.id);
      }
    }, 300);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [ready, list]);

  // Older conversations arrive as titles. Fetch only the selected transcript.
  const missingChat = chat && !chat.turns ? chat.id : null;
  useEffect(() => {
    setChatError("");
    if (opening || !missingChat) return;
    const controller = new AbortController();
    const { signal } = controller;
    const ticket = seq.current;
    api(url + "/chats/" + encodeURIComponent(missingChat), null, "GET", signal)
      .then((full) => {
        if (signal.aborted || ticket !== seq.current) return;
        setData((d) => ({
          ...d,
          chats: d.chats.map((c) => (c.id === full.id ? full : c)),
        }));
      })
      .catch((e) => {
        if (!signal.aborted && ticket === seq.current) setChatError(e.message);
      });
    return () => controller.abort();
  }, [url, opening, missingChat, retryChat]);
  useEffect(() => {
    const key = (e) => {
      if (e.key === "Escape") {
        close();
        if (innerWidth <= 760) setLeft(false);
        if (innerWidth < 1130) setRight(false);
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        navigate("search");
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "j") {
        e.preventDefault();
        newChat();
      }
    };
    const resize = () => {
      if (innerWidth < 1130) setRight(false);
      if (innerWidth <= 760) setLeft(false);
    };
    document.addEventListener("keydown", key);
    window.addEventListener("resize", resize);
    return () => {
      document.removeEventListener("keydown", key);
      window.removeEventListener("resize", resize);
    };
  }, []);
  const open = React.useCallback(
    async (s) => {
      const ticket = seq.current;
      try {
        let file = s;
        if (s.revision && s.revision !== data.revision && s.body)
          file = { ...s, stale: true };
        else
          file = {
            ...s,
            ...(await api(url + "/file?path=" + encodeURIComponent(s.path))),
          };
        if (ticket === seq.current) modal({ type: "file", file });
      } catch (e) {
        if (ticket === seq.current) notify(e.message);
      }
    },
    [url, data?.revision],
  );
  const closeExplorer = React.useCallback(() => setRight(false), []);
  const latestSources = chat?.turns?.at(-1)?.sources;
  const activePaths = React.useMemo(
    () => latestSources?.map((s) => s.path),
    [latestSources],
  );
  async function send() {
    if (!q.trim() || pending || missingChat || opening) return;
    beginMutation(repo.id);
    const question = q.trim(),
      ticket = seq.current,
      origin = navVersion.current;
    setPending(question);
    setQ("");
    popup("");
    const bottom = () =>
      setTimeout(() => {
        if (scroll.current)
          scroll.current.scrollTop = scroll.current.scrollHeight;
      }, 50);
    bottom();
    try {
      const result = await api(url + "/ask", {
        question,
        scope: scope || null,
        chat: chat?.id,
        mode,
      });
      if (ticket !== seq.current) {
        recent.current.delete(repo.id);
        return;
      }
      const withAnswer = (d) => ({
        ...d,
        chats: [result, ...d.chats.filter((c) => c.id !== result.id)],
      });
      remember(repo.id, withAnswer(data));
      setData(withAnswer);
      if (origin === navVersion.current) {
        select(result.id);
        bottom();
      }
    } catch (e) {
      if (ticket !== seq.current) return;
      notify(e.message);
      if (origin === navVersion.current) setQ(question);
    } finally {
      modifying.current.delete(repo.id);
      if (ticket === seq.current) setPending("");
    }
  }
  async function remove() {
    beginMutation(repo.id);
    const ticket = seq.current;
    try {
      if (dialog.chat) {
        await api(url + "/chats/" + dialog.chat.id, null, "DELETE");
        if (ticket !== seq.current) return;
        setData((d) => ({
          ...d,
          chats: d.chats.filter((c) => c.id !== dialog.chat.id),
        }));
        if (chat?.id === dialog.chat.id) navigate("chat");
      } else {
        await api(url, null, "DELETE");
        if (ticket !== seq.current) return;
        await load("demo");
      }
      close();
    } catch (e) {
      notify(e.message);
    } finally {
      modifying.current.delete(repo.id);
      recent.current.delete(repo.id);
    }
  }
  const copy = React.useCallback(async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      notify("Copied to clipboard");
    } catch {
      notify("Clipboard unavailable. Select the text to copy it.");
    }
  }, []);
  const importer = (target) => {
    popup("");
    modal({ type: "import", target });
  };
  const changeScope = (p) => {
    navigate("chat");
    focus(p);
  };
  const toggle = (m) => popup(menu === m ? "" : m);
  const settings = () => {
    popup("");
    modal({ type: "settings" });
  };
  if (!data)
    return (
      <div className="loading">
        {mark}
        <b>CodeMind</b>
        {toast || "Opening workspace…"}
        {toast && <button onClick={() => load("demo")}>Retry</button>}
      </div>
    );
  return (
    <div className="app" onClick={() => popup("")}>
      {left && (
        <div className="curtain navshade" onClick={() => setLeft(false)} />
      )}
      {left && (
        <aside className="nav">
          <div className="brand">
            {mark}CodeMind
            <button
              className="icon"
              title="Hide sidebar"
              onClick={() => setLeft(false)}
            >
              <PanelLeft />
            </button>
          </div>
          <div className="relative" onClick={(e) => e.stopPropagation()}>
            <button className="repo" onClick={() => toggle("repo")}>
              <Github />
              <div className="min-w-0">
                <b className="truncate block">{(opening || repo).name}</b>
                <small>
                  <GitBranch />
                  {(opening || repo).branch}
                </small>
              </div>
              <ChevronsUpDown />
            </button>
            {menu === "repo" && (
              <div className="popover">
                <small>Repositories</small>
                {list.map((r) => (
                  <button
                    key={r.id}
                    onClick={() => load(r.id, true)}
                    onPointerEnter={() => anticipate(r.id)}
                    onPointerLeave={() => clearTimeout(hoverTimer.current)}
                    onFocus={() => anticipate(r.id)}
                    onBlur={() => clearTimeout(hoverTimer.current)}
                  >
                    <Box />
                    <span className="truncate">{r.name}</span>
                    {r.id === (opening || repo).id && <Check />}
                  </button>
                ))}
                <button className="blue" onClick={() => importer(null)}>
                  <Plus />
                  Import repository
                </button>
              </div>
            )}
          </div>
          {!opening && (
            <>
              <button className="primary new" onClick={newChat}>
                <Plus />
                New chat<kbd>Ctrl J</kbd>
              </button>
              {[
                [Search, "search"],
                [Network, "graph"],
                [BookOpen, "docs"],
              ].map(([Icon, k]) => (
                <button
                  key={k}
                  className={"navitem " + (view === k ? "current" : "")}
                  onClick={() => navigate(k)}
                >
                  <Icon />
                  {modes[k]}
                  {k === "search" && <kbd>Ctrl K</kbd>}
                </button>
              ))}
              <h4>Recent chats</h4>
              <div className="recent">
                {data.chats.map((c) => (
                  <div
                    className={"rowline " + (chat === c ? "current" : "")}
                    key={c.id}
                  >
                    <button
                      className="navitem"
                      onClick={() => navigate("chat", c.id)}
                    >
                      <MessageSquare />
                      <span className="truncate">{c.title}</span>
                    </button>
                    <button
                      className="del"
                      title="Delete chat"
                      onClick={() => modal({ type: "remove", chat: c })}
                    >
                      <Trash2 />
                    </button>
                  </div>
                ))}
                {!data.chats.length && <small>No conversations yet</small>}
              </div>
              <button className="navitem" onClick={() => importer(null)}>
                <Plus />
                Import repository
              </button>
              <button className="navitem" onClick={settings}>
                <Settings />
                Settings
              </button>
            </>
          )}
          <div className="profile">
            <span className="avatar">{initials}</span>
            <div className="min-w-0">
              <b className="truncate block" title={user.username}>
                {user.username}
              </b>
              <small>Private workspace</small>
            </div>
            <button
              className="icon"
              aria-label="Sign out"
              title="Sign out"
              onClick={logout}
            >
              <LogOut />
            </button>
          </div>
        </aside>
      )}
      {opening ? (
        <section className="workspace loading" role="status" aria-busy="true">
          <LoaderCircle className="animate-spin" />
          Opening {opening.name}…
        </section>
      ) : (
        <section className="workspace">
          <header>
            {!left && (
              <button
                title="Show sidebar"
                className="icon"
                onClick={() => setLeft(true)}
              >
                <PanelLeft />
              </button>
            )}
            <div className="heading">
              <span className="crumb">
                {repo.name}
                <ChevronRight />
              </span>
              <b className="truncate">
                {view === "chat" ? chat?.title || "New chat" : modes[view]}
              </b>
            </div>
            <button className="indexed" onClick={settings}>
              <i />
              Indexed
            </button>
            {view === "chat" && chat?.turns && (
              <button
                className="icon"
                title="Export conversation"
                onClick={() =>
                  download(
                    "CodeMind-chat.md",
                    chat.turns
                      .map((t) => "## " + t.question + "\n\n" + answerText(t))
                      .join("\n\n"),
                  )
                }
              >
                <Download />
              </button>
            )}
            <button
              title="Toggle file explorer"
              className={"icon " + (right ? "blueicon" : "")}
              onClick={() => setRight(!right)}
            >
              <PanelRight />
            </button>
          </header>
          <div className="flex min-h-0 grow">
            <main>
              <div className="scroll" ref={scroll}>
                <div
                  className={"content " + (view === "chat" ? "" : "page")}
                  key={repo.id + view}
                >
                  {view === "chat" && (
                    <>
                      {missingChat && (
                        <div role="status" className="row">
                          {chatError ? (
                            <>
                              {chatError}{" "}
                              <button
                                className="secondary"
                                onClick={() => setRetryChat((n) => n + 1)}
                              >
                                Retry
                              </button>
                            </>
                          ) : (
                            <>
                              <LoaderCircle className="animate-spin" /> Opening
                              conversation…
                            </>
                          )}
                        </div>
                      )}
                      {chat?.turns && (
                        <Transcript
                          key={chat.id}
                          {...{ chat, open, modal, copy, initials }}
                        />
                      )}
                      {!chat && !pending && (
                        <div className="empty">
                          {mark}
                          <h1>Ask about {repo.name}</h1>
                          <p>
                            {mode === "groq"
                              ? "Groq receives your question and selected repository context to generate an answer."
                              : groq
                                ? "Local search runs on the CodeMind server."
                                : "Local search is active. Set GROQ_API_KEY and GROQ_MODEL in .env and restart to enable Groq."}
                          </p>
                          {[
                            "Where is " +
                              (data.symbols[0]?.symbol ||
                                base(Object.keys(data.files)[0])) +
                              " defined?",
                            "How are errors handled?",
                            "Which files contain tests?",
                          ].map((x) => (
                            <button
                              key={x}
                              onClick={() => {
                                setQ(x);
                                area.current.focus();
                              }}
                            >
                              {x}
                              <ArrowUp />
                            </button>
                          ))}
                        </div>
                      )}
                      {pending && (
                        <>
                          <div className="question">
                            <div>{pending}</div>
                          </div>
                          <div className="row">
                            <LoaderCircle className="animate-spin" />
                            {mode === "groq"
                              ? "Asking Groq…"
                              : "Searching " + repo.name + "…"}
                          </div>
                        </>
                      )}
                    </>
                  )}
                  {view === "search" && (
                    <SearchView {...{ url, open, notify }} />
                  )}
                  {view === "graph" && <Graph {...{ data, open }} />}
                  {view === "docs" && <Docs {...{ repo, data, open }} />}
                </div>
              </div>
              {view === "chat" && (
                <div className="composewrap">
                  <div
                    className="composer"
                    onClick={(e) => e.stopPropagation()}
                  >
                    {scope && (
                      <button className="cite" onClick={() => focus("")}>
                        {scope}
                        <X />
                      </button>
                    )}
                    <textarea
                      ref={area}
                      value={q}
                      onChange={(e) => setQ(e.target.value)}
                      maxLength={1600}
                      rows={1}
                      placeholder={
                        mode === "groq"
                          ? "Ask Groq about this codebase…"
                          : "Search this codebase locally…"
                      }
                      onKeyDown={(e) => {
                        if (
                          e.key === "Enter" &&
                          !e.shiftKey &&
                          !e.nativeEvent.isComposing
                        ) {
                          e.preventDefault();
                          send();
                        }
                      }}
                    />
                    <div className="row">
                      <button
                        className="context"
                        onClick={() => modal({ type: "scope" })}
                      >
                        <AtSign />
                        Add context
                      </button>
                      <span className="grow" />
                      <div className="relative">
                        <button
                          className="context"
                          onClick={() => toggle("mode")}
                        >
                          {mode === "groq" ? <Cloud /> : <Cpu />}
                          {mode === "groq" ? "Groq" : "Local search"}
                          <ChevronDown />
                        </button>
                        {menu === "mode" && (
                          <div className="popover up">
                            <button
                              onClick={() => {
                                setMode("local");
                                popup("");
                              }}
                            >
                              <Cpu />
                              Local search
                            </button>
                            <button
                              onClick={() => {
                                popup("");
                                modal({ type: "groq" });
                              }}
                            >
                              <Cloud />
                              Groq AI
                            </button>
                          </div>
                        )}
                      </div>
                      <button
                        className="send"
                        title="Send question"
                        disabled={!!pending || !!missingChat || !q.trim()}
                        onClick={send}
                      >
                        <ArrowUp />
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </main>
            {right && (
              <>
                <div
                  className="curtain fileshade"
                  onClick={() => setRight(false)}
                />
                <Explorer
                  key={repo.id}
                  files={data.files}
                  open={open}
                  active={activePaths}
                  close={closeExplorer}
                />
              </>
            )}
          </div>
        </section>
      )}
      {dialog?.type === "file" && (
        <Viewer
          file={dialog.file}
          {...{ close, copy }}
          focus={() => changeScope(dialog.file.path)}
        />
      )}
      {dialog?.type === "scope" && (
        <Modal title="Limit search to one file" close={close}>
          <div className="filelist">
            {Object.keys(data.files)
              .sort()
              .map((p) => (
                <button
                  key={p}
                  onClick={() => {
                    focus(p);
                    close();
                    area.current.focus();
                  }}
                >
                  <Glyph path={p} />
                  {p}
                </button>
              ))}
          </div>
        </Modal>
      )}
      {dialog?.type === "flow" && (
        <Modal
          title={
            dialog.turn.mode === "Example" ? "Checkout flow" : "Direct calls"
          }
          wide
          close={close}
        >
          <Flow turn={dialog.turn} open={open} />
        </Modal>
      )}
      {dialog?.type === "import" && (
        <Importer
          uploadMiB={uploadMiB}
          sharedProgress={sharedProgress}
          target={dialog.target}
          close={close}
          done={async (id) => {
            await load(id);
            notify("Repository indexed");
          }}
        />
      )}
      {dialog?.type === "remove" && (
        <Modal
          title={dialog.chat ? "Delete chat?" : "Delete repository?"}
          close={close}
        >
          <div className="form">
            <p>
              {dialog.chat
                ? "This removes the conversation from your workspace."
                : "This permanently removes the local index, source files and conversations."}
            </p>
            <button className="danger" onClick={remove}>
              Delete permanently
            </button>
          </div>
        </Modal>
      )}
      {["settings", "groq"].includes(dialog?.type) && (
        <Modal
          title={dialog.type === "groq" ? "Groq AI" : "Workspace settings"}
          close={close}
        >
          <div className="form">
            {dialog.type === "settings" && (
              <>
                <small>CodeMind · Sidebar v2</small>
                <h3>
                  {repo.name} · {repo.kind}
                </h3>
                <p>
                  {repo.count} files · {data.chunks} chunks ·{" "}
                  {data.symbols.length} symbols
                  <br />
                  {data.embedded} chunks embedded and {data.reused}{" "}
                  {data.reused === 1 ? "file" : "files"} reused on last index.
                </p>
                {repo.id !== "demo" && (
                  <div className="row">
                    <button
                      className="secondary"
                      onClick={() => importer(repo)}
                    >
                      <RefreshCw />
                      Refresh index
                    </button>
                    <button
                      className="danger"
                      onClick={() => modal({ type: "remove" })}
                    >
                      Remove
                    </button>
                  </div>
                )}
                <button className="secondary" onClick={() => importer(null)}>
                  <Plus />
                  Import repository
                </button>
              </>
            )}
            <h3>Answer mode</h3>
            <p>
              Configured workspaces start new chats with Groq. Local search runs
              on the CodeMind server. Groq sends your question, up to three
              previous exchanges and selected code excerpts or a project summary
              to Groq for generated answers.
            </p>
            {!groq && (
              <div className="notice">
                To enable Groq, set GROQ_API_KEY and GROQ_MODEL in the project’s
                .env file and restart the server.
              </div>
            )}
            <div className="tabs">
              <button
                className={mode === "local" ? "on" : ""}
                onClick={() => {
                  setMode("local");
                  close();
                }}
              >
                <Cpu />
                Local search
              </button>
              <button
                disabled={!groq}
                className={mode === "groq" ? "on" : ""}
                onClick={() => {
                  setMode("groq");
                  close();
                }}
              >
                <Cloud />
                Use Groq
              </button>
            </div>
          </div>
        </Modal>
      )}
      {toast && (
        <div role="status" className="toast">
          {toast}
        </div>
      )}
    </div>
  );
}
createRoot(document.querySelector("#root")).render(
  <Access>
    {(user, logout) => <App key={user.id} user={user} logout={logout} />}
  </Access>,
);
