"""Exercise the serverless request path with the test suite's isolated SQLite DB."""
import json

import pytest
from fastapi.testclient import TestClient

from test_app import app, archive, register, always_offline
from backend import store, main


@pytest.fixture(scope="module")
def client():
    with TestClient(app, base_url="https://progress.example", client=("progress-test", 50000)) as c:
        register(c, "progress-check")
        yield c


@pytest.fixture
def serverless(monkeypatch):
    monkeypatch.setattr(store, "SERVERLESS", True)


def events(response):
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/x-ndjson")
    assert response.headers["cache-control"] == "private, no-store"
    return [json.loads(line) for line in response.iter_lines() if line]


def test_stream_zip_and_refresh(client, serverless):
    data = archive({f"code{i}.py": f"def item{i}(): return {i}" for i in range(25)})
    url = "/api/import?progress=true"
    files = {"archive": ("example.zip", data)}
    records = events(client.post(url, files=files))
    pct = [item["percent"] for item in records]
    assert pct == sorted(pct)
    assert pct[:2] == [5, 12] and pct[-2:] == [96, 100]
    assert len([msg for msg in records if msg.get("message", "").startswith("Embedding")]) >= 3
    assert all("repo" not in msg and msg["percent"] < 100 for msg in records[:-1])
    repo = records[-1]["repo"]
    assert len(client.get(f"/api/repos/{repo}").json()["files"]) == 25
    refresh = events(client.post(url, files=files, data={"target": repo}))
    assert refresh[-1] == dict(repo=repo, percent=100)
    assert client.get(f"/api/repos/{repo}").json()["reused"] == 25


def test_stream_github(client, serverless, monkeypatch):
    def fetch(url, branch):
        assert url == "https://github.com/example/project" and branch == "main"
        return "project", branch, {"hello.py": "def greeting(): return 'hello'"}

    monkeypatch.setattr(main.ingest, "github", fetch)
    form = {"url": "https://github.com/example/project", "branch": "main"}
    output = events(client.post("/api/import?progress=true", data=form))
    assert "GitHub" in output[0]["message"]
    assert output[-1]["repo"] and output[-1]["percent"] == 100
    assert "hello.py" not in str(output)


def test_stream_failure_and_upload_limit(client, serverless):
    url = "/api/import?progress=true"
    failed = events(client.post(url, files={"archive": ("broken.zip", b"broken")}))
    assert "ZIP" in failed[-1]["error"]
    assert not any("repo" in e or e.get("percent") == 100 for e in failed)
    large = client.post(url, files={"archive": ("big.zip", b"x" * (4 * 1024**2 + 1))})
    assert large.status_code == 413
    assert "4 MiB" in large.json()["detail"]


def test_stream_auth_and_scope(client, serverless):
    url = "/api/import?progress=true"
    files = {"archive": ("mine.zip", archive({"x.py": "print(1)"}))}
    with TestClient(app, base_url="https://progress.example", client=("progress-test", 50000)) as other:
        assert other.post(url, files=files).status_code == 401
        register(other, "progress-other")
        repo = events(client.post(url, files=files))[-1]["repo"]
        assert other.post(url, files=files, data={"target": repo}).status_code == 404
        assert other.get("/api/repos/" + repo).status_code == 404


def test_original_json_compatible(client, serverless):
    files = {"archive": ("simple.zip", archive({"sample.py": "print(2)"}))}
    response = client.post("/api/import", files=files)
    assert response.json()["percent"] == 100 and response.json()["repo"]


def test_local_browser_keeps_polling(client):
    files = {"archive": ("local.zip", archive({"main.py": "print(3)"}))}
    result = client.post("/api/import?progress=true", files=files)
    job = result.json()["id"]
    assert client.get("/api/jobs/" + job).status_code == 200
