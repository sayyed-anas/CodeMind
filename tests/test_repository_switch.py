"""Run with the main suite using its isolated SQLite database."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from test_app import app, register, upload, always_offline
from backend import store


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        register(c, "switch-test-user")
        yield c


def test_compact_navigation_fetches_only_the_latest_chat(client, monkeypatch):
    url = "/api/repos/demo"
    full = client.get(url).json()

    def no_snapshot(*args):
        raise AssertionError("Switch should not load embeddings or all chat bodies")

    monkeypatch.setattr(store, "data", no_snapshot)
    monkeypatch.setattr(store, "chats", no_snapshot)
    result = client.get(url, params={"compact": True})
    assert result.status_code == 200
    assert result.headers["cache-control"] == "private, no-store"
    compact = result.json()
    assert compact["chats"][0] == full["chats"][0]
    assert compact["chats"][1:] == [
        dict(id=c["id"], title=c["title"]) for c in full["chats"][1:]
    ]
    for k in ("files", "symbols", "edges", "revision", "embedded", "chunks", "reused"):
        assert compact[k] == full[k]
    old = full["chats"][-1]
    assert client.get(url + "/chats/" + old["id"]).json() == old


def test_older_repo_upgrades_once_then_refreshes(client):
    rid = upload(client, {"main.py": "def first(): return 1"})["repo"]
    owner = client.get("/api/auth/session").json()["user"]["id"]
    params = {"owner": owner, "repo": rid}
    url = "/api/repos/" + rid
    condition = " WHERE owner=:owner AND repo=:repo"
    with store.engine.begin() as db:
        db.execute(text("DELETE FROM cm_repo_views" + condition), params)
    compact = client.get(url + "?compact=true").json()
    assert compact["chats"] == []
    assert compact["symbols"][0]["symbol"] == "first"
    with store.engine.connect() as db:
        row = db.execute(text("SELECT revision FROM cm_repo_views" + condition), params)
        assert row.scalar() == compact["revision"]
    upload(client, {"other.py": "def newer(): return 2"}, rid)
    updated = client.get(url + "?compact=true").json()
    assert list(updated["files"]) == ["other.py"]
    assert updated["revision"] != compact["revision"]
    assert client.delete(url).is_success
    assert client.get(url + "?compact=true").status_code == 404
    with store.engine.connect() as db:
        row = db.execute(text("SELECT revision FROM cm_repo_views" + condition), params)
        assert row.scalar() is None


def test_switch_endpoints_are_account_scoped(client):
    rid = upload(client, {"privatefile.py": "def hello(): return 4"})["repo"]
    url = "/api/repos/" + rid
    cid = client.post(url + "/ask", json={"question": "hello"}).json()["id"]
    with TestClient(app) as second:
        assert second.get(url + "?compact=true").status_code == 401
        register(second, "isolated-switch-test")
        assert second.get(url + "?compact=true").status_code == 404
        assert second.get(url + "/chats/" + cid).status_code == 404
        assert second.get("/api/repos/demo/chats/" + cid).status_code == 404
    assert client.delete(url).is_success
