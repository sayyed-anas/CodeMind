"""Runs against a temporary local database and the actual bundled encoder."""

import os
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import time
from zipfile import ZipFile
import pytest
from fastapi.testclient import TestClient

os.environ["REGISTRATION_CODE"] = ""
os.environ["PUBLIC_ORIGIN"] = ""
os.environ["COOKIE_SECURE"] = "0"
dbdir = TemporaryDirectory()
os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(dbdir.name) / "test.db")
from backend.main import app
from backend import ingest


@pytest.fixture(autouse=True)
def always_offline(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    monkeypatch.delenv("REGISTRATION_CODE", raising=False)


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        register(c, "reader")
        yield c


def register(client, name):
    res = client.post(
        "/api/auth/register",
        json={"username": name, "password": "example-password-1952"},
    )
    assert res.status_code == 200, res.text
    client.headers["X-CM-Session"] = res.json()["csrf"]
    return res.json()


def archive(files):
    buff = io.BytesIO()
    with ZipFile(buff, "w") as z:
        for p, s in files.items():
            z.writestr(p, s)
    return buff.getvalue()


def upload(client, files, target=""):
    r = client.post(
        "/api/import",
        data={"target": target},
        files={"archive": ("fixture.zip", archive(files))},
    )
    assert r.is_success, r.text
    for _ in range(250):
        job = client.get("/api/jobs/" + r.json()["id"]).json()
        if "repo" in job or "error" in job:
            return job
        time.sleep(0.04)
    raise AssertionError("Import timed out")


def test_demo_links(client):
    data = client.get("/api/repos/demo").json()
    assert ["src/api/checkout.ts", "src/services/cart.ts"] in data["edges"]
    assert len(data["chats"]) == 3
    for chat in data["chats"]:
        for s in chat["turns"][0]["sources"]:
            file = client.get(
                "/api/repos/demo/file", params={"path": s["path"]}
            ).json()["body"]
            assert "\n".join(file.splitlines()[s["start"] - 1 : s["end"]]) == s["body"]


def test_traversal_and_secrets():
    with pytest.raises(ValueError):
        ingest.unpack(archive({"../secret.py": "print(1)"}))
    files = ingest.unpack(
        archive(
            {
                "a/.env": "private",
                "a/node_modules/x.ts": "dependency",
                "a/credentials.json": "key",
                "a/src/main.py": "abc",
            }
        )
    )
    assert files == {"src/main.py": "abc"}


def test_reject_non_github():
    with pytest.raises(ValueError):
        ingest.github("https://example.org/foo/bar", "main")


def test_search(client):
    r = client.post(
        "/api/repos/demo/search",
        json={"question": "where are payment tokens declined?"},
    )
    assert r.json()[0]["path"] == "src/services/payment.ts"
    assert all("v" not in c for c in r.json())


def test_trace(client):
    r = client.post(
        "/api/repos/demo/ask", json={"question": "How does the checkout flow work?"}
    ).json()
    assert [s["symbol"] for s in r["turns"][0]["sources"]] == [
        "checkout",
        "validateCart",
        "processPayment",
        "saveOrder",
    ]
    assert len(r["turns"][0]["flow"]) == 4


def test_refresh_history_and_delete(client):
    files = {
        "repo/one.py": "def one():\n    return 1",
        "repo/two.py": "def two():\n    return 2",
    }
    repo = upload(client, files)["repo"]
    path = "/api/repos/" + repo
    chat = client.post(
        path + "/ask", json={"question": "one", "scope": "one.py"}
    ).json()
    assert chat["turns"][0]["sources"][0]["path"] == "one.py"
    files["repo/two.py"] = "def three():\n    return 3"
    assert upload(client, files, repo)["repo"] == repo
    d = client.get(path).json()
    assert d["reused"] == 1 and d["embedded"] == 1
    assert d["chats"][0]["id"] == chat["id"]
    assert d["revision"] != chat["turns"][0]["revision"]
    assert {s["symbol"] for s in d["symbols"]} == {"one", "three"}
    assert "error" in upload(client, {"x.bin": "invalid"}, repo)
    assert client.get(path).json()["revision"] == d["revision"]
    assert client.delete(path + "/chats/" + chat["id"]).is_success
    assert not client.get(path).json()["chats"]
    assert client.delete(path).is_success
    assert client.get(path).status_code == 404


def test_groq_disabled(client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert (
        client.post(
            "/api/repos/demo/ask", json={"mode": "groq", "question": "checkout"}
        ).status_code
        == 400
    )


def test_mock_generation(client, monkeypatch):
    import httpx

    monkeypatch.setenv("GROQ_API_KEY", "test")
    monkeypatch.setenv("GROQ_MODEL", "fake")

    def fake(url, **kwargs):
        assert "src/services/payment.ts" in kwargs["json"]["messages"][-1]["content"]
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [{"message": {"content": "Payment uses a simulator [1]."}}]
            },
        )

    monkeypatch.setattr(httpx, "post", fake)
    r = client.post(
        "/api/repos/demo/ask", json={"question": "processPayment", "mode": "groq"}
    )
    assert r.json()["turns"][0]["answer"] == "Payment uses a simulator [1]."


def test_origin_and_file_scope(client):
    assert (
        client.post(
            "/api/repos/demo/search",
            json={"question": "test"},
            headers={"origin": "https://example.org"},
        ).status_code
        == 403
    )
    assert (
        client.get("/api/repos/demo/file", params={"path": "../.env"}).status_code
        == 404
    )


def test_technology_question_after_search(client):
    files = {
        "src/ProjectDetailForm.jsx": "export const ProjectDetailForm = () => null",
        "package.json": '{"dependencies":{"react":"18","axios":"1"}}',
    }
    repo = upload(client, files)["repo"]
    path = "/api/repos/" + repo + "/ask"
    prior = client.post(path, json={"question": "ProjectDetailForm"}).json()
    r = client.post(
        path,
        json={
            "question": "Which Technology is used in this project",
            "chat": prior["id"],
        },
    )
    answer = r.json()["turns"][-1]
    assert answer["mode"] == "Project analysis"
    assert "React" in answer["answer"] and "Axios" in answer["answer"]
    assert "ProjectDetailForm" not in answer["answer"]
    assert "package.json" in {s["path"] for s in answer["sources"]}
    assert client.delete("/api/repos/" + repo).is_success


def test_default_groq_including_overviews(client, monkeypatch):
    import httpx

    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.setenv("GROQ_MODEL", "fake-model")
    calls = []

    def fake(url, **kwargs):
        calls.append(kwargs["json"]["messages"][-1]["content"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": "Mock answer [1]."}}]},
        )

    monkeypatch.setattr(httpx, "post", fake)
    assert client.get("/api/repos").json()["groq"]
    for question in (
        "How does checkout work?",
        "Which technology is used in this project?",
    ):
        r = client.post("/api/repos/demo/ask", json={"question": question})
        assert r.json()["turns"][0]["mode"] == "Groq"
    assert "TypeScript" in calls[1]
    result = client.post(
        "/api/repos/demo/ask", json={"question": "checkout", "mode": "local"}
    ).json()
    assert result["turns"][0]["mode"] == "Local search"
    assert len(calls) == 2


def test_fallback_missing_config(client, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.setenv("GROQ_MODEL", " ")
    assert not client.get("/api/repos").json()["groq"]
    r = client.post("/api/repos/demo/ask", json={"question": "payment"})
    assert r.json()["turns"][0]["mode"] == "Local search"


def test_provider_error_does_not_silently_change_mode(client, monkeypatch):
    import httpx

    monkeypatch.setenv("GROQ_API_KEY", "fake-key")
    monkeypatch.setenv("GROQ_MODEL", "fake-model")

    def fake(url, **kwargs):
        return httpx.Response(429, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx, "post", fake)
    r = client.post("/api/repos/demo/ask", json={"question": "checkout"})
    assert r.status_code == 502 and "Groq" in r.json()["detail"]


def test_signed_out_access_is_denied(client):
    with TestClient(app) as anon:
        for url in [
            "/api/repos",
            "/api/repos/demo",
            "/api/repos/demo/file?path=README.md",
            "/api/jobs/anything",
        ]:
            assert anon.get(url).status_code == 401
        for url in ["/api/repos/demo/ask", "/api/repos/demo/search"]:
            assert anon.post(url, json={"question": "payment"}).status_code == 401
        assert anon.post("/api/import", data={"url": "invalid"}).status_code == 401
        assert anon.delete("/api/repos/demo").status_code == 401
        assert anon.delete("/api/repos/demo/chats/example3").status_code == 401


def test_workspace_boundary(client, monkeypatch):
    alice = client
    with TestClient(app) as bob:
        b = register(bob, "account-b")
        private = {
            "src/unique.py": "def only_alice():\n    return 'ALICE_PRIVATE_MARKER'"
        }
        rid = upload(alice, private)["repo"]
        path = "/api/repos/" + rid
        conversation = alice.post(path + "/ask", json={"question": "only_alice"}).json()
        assert "ALICE_PRIVATE_MARKER" in str(conversation)
        cid = conversation["id"]
        listing = bob.get("/api/repos")
        assert rid not in listing.text
        assert listing.headers["cache-control"] == "private, no-store"
        from backend import main

        job = next(
            job for (owner, job), value in main.jobs.items() if value.get("repo") == rid
        )
        assert bob.get("/api/jobs/" + job).status_code == 404
        assert bob.get(path).status_code == 404
        assert (
            bob.get(path + "/file", params={"path": "src/unique.py"}).status_code == 404
        )
        assert (
            bob.post(path + "/search", json={"question": "only_alice"}).status_code
            == 404
        )
        assert (
            bob.post(
                path + "/ask",
                json={"question": "only_alice", "chat": cid, "mode": "groq"},
            ).status_code
            == 404
        )
        assert (
            bob.post(
                "/api/repos/demo/ask", json={"question": "hello", "chat": cid}
            ).status_code
            == 404
        )
        assert bob.delete(path + "/chats/" + cid).status_code == 404
        assert bob.delete(path).status_code == 404
        assert (
            bob.post(
                "/api/import",
                data={"target": rid},
                files={"archive": ("file.zip", archive(private))},
            ).status_code
            == 404
        )
        assert (
            bob.get(
                path, headers={"X-CM-Session": alice.headers["X-CM-Session"]}
            ).status_code
            == 403
        )
        assert bob.get("/api/repos", headers={"X-CM-Session": ""}).status_code == 403
        assert "ALICE_PRIVATE_MARKER" in alice.get(path).text
        # The same file path, repository name and questions must use separate vectors.
        rid2 = upload(
            bob, {"src/unique.py": "def only_bob():\n    return 'BOB_PRIVATE_MARKER'"}
        )["repo"]
        assert rid2 != rid
        resp = bob.post("/api/repos/" + rid2 + "/search", json={"question": "only_bob"})
        assert (
            "BOB_PRIVATE_MARKER" in resp.text
            and "ALICE_PRIVATE_MARKER" not in resp.text
        )
        assert (
            "BOB_PRIVATE_MARKER"
            not in alice.post(path + "/search", json={"question": "only_bob"}).text
        )
        assert alice.delete(path).status_code == 200
        assert bob.get("/api/repos/" + rid2).status_code == 200


def test_sample_conversations_private(client):
    with TestClient(app) as other:
        register(other, "demo-b")
        marker = "checkout UNIQUE_CONVERSATION_A"
        r = client.post(
            "/api/repos/demo/ask", json={"question": marker, "chat": "example3"}
        )
        assert marker in r.text
        assert marker not in other.get("/api/repos/demo").text
        assert other.delete("/api/repos/demo/chats/example3").is_success
        assert marker in client.get("/api/repos/demo").text


def test_signout_and_login(client):
    with TestClient(app) as other:
        name = "test-signout"
        identity = register(other, name)
        token = other.cookies.get("cm_session")
        assert other.post("/api/auth/logout").status_code == 200
        other.cookies.set("cm_session", token)
        assert other.get("/api/repos").status_code == 401
        other.cookies.clear()
        assert (
            other.post(
                "/api/auth/login",
                json={"username": name, "password": "invalid-password"},
            ).status_code
            == 401
        )
        r = other.post(
            "/api/auth/login",
            json={"username": name, "password": "example-password-1952"},
        )
        assert r.json()["id"] == identity["id"]
        assert (
            "httponly" in r.headers["set-cookie"].lower()
            and "samesite=strict" in r.headers["set-cookie"].lower()
        )
        assert other.get("/api/repos").status_code == 403
        other.headers["X-CM-Session"] = r.json()["csrf"]
        assert other.get("/api/repos").is_success
        from backend import store
        from sqlalchemy import text

        with store.engine.begin() as db:
            db.execute(
                text("UPDATE cm_sessions SET expires=0 WHERE owner=:uid"),
                dict(uid=identity["id"]),
            )
        assert other.get("/api/repos").status_code == 401


def test_optional_invite_and_duplicate(client, monkeypatch):
    monkeypatch.setenv("REGISTRATION_CODE", "invite-example")
    details = dict(username="Reader", password="example-password-1952")
    with TestClient(app) as outsider:
        assert outsider.post("/api/auth/register", json=details).status_code == 403
        assert (
            outsider.post(
                "/api/auth/register", json={**details, "invite": "invite-example"}
            ).status_code
            == 409
        )
        assert (
            outsider.post(
                "/api/auth/login",
                json=details,
                headers={"Origin": "https://other.example"},
            ).status_code
            == 403
        )


def test_earlier_repos_unassigned_until_explicit_transfer(client):
    from sqlalchemy import text
    import json, zlib
    from backend import store
    from migrate_legacy import assign

    with store.engine.begin() as db:
        db.execute(
            text(
                "CREATE TABLE repos (id TEXT, revision TEXT, info TEXT, snapshot BLOB)"
            )
        )
        db.execute(
            text(
                "CREATE TABLE conversations (id TEXT, repo TEXT,history TEXT,updated REAL)"
            )
        )
        db.execute(
            text("INSERT INTO repos VALUES ('legacy','rev',:info,:blob)"),
            dict(
                info=json.dumps({"id": "legacy", "name": "previous-import"}),
                blob=zlib.compress(
                    json.dumps({"files": {"a.py": "legacy content"}}).encode()
                ),
            ),
        )
        db.execute(
            text("INSERT INTO conversations VALUES ('chat','legacy',:history,1)"),
            dict(history=json.dumps({"id": "chat", "title": "hidden history"})),
        )
    with TestClient(app) as new:
        register(new, "migrated-owner")
        assert "previous-import" not in new.get("/api/repos").text
        assert new.get("/api/repos/legacy").status_code == 404
        rid = assign("legacy", "migrated-owner")
        assert (
            new.get("/api/repos/" + rid + "/file?path=a.py").json()["body"]
            == "legacy content"
        )
        assert client.get("/api/repos/" + rid).status_code == 404
        assert not store.chats(new.get("/api/auth/session").json()["user"]["id"], rid)
        with pytest.raises(ValueError):
            assign("legacy", "reader")


def test_groq_history_is_owner_scoped_in_same_sample(client, monkeypatch):
    import httpx

    with TestClient(app) as other:
        register(other, "groq-test-b")
        first = client.post(
            "/api/repos/demo/ask",
            json={"chat": "example2", "question": "payment first_account_only"},
        )
        assert first.status_code == 200
        prompts = []

        def fake(url, **kwargs):
            prompts.append(str(kwargs["json"]["messages"]))
            return httpx.Response(
                200,
                request=httpx.Request("POST", url),
                json={"choices": [{"message": {"content": "Private answer [1]."}}]},
            )

        monkeypatch.setenv("GROQ_API_KEY", "fake")
        monkeypatch.setenv("GROQ_MODEL", "demo-model")
        monkeypatch.setattr(httpx, "post", fake)
        second = other.post(
            "/api/repos/demo/ask",
            json={"chat": "example2", "question": "payment second_account_only"},
        )
        assert second.status_code == 200
        assert len(prompts) == 1 and "second_account_only" in prompts[0]
        assert "first_account_only" not in prompts[0]
        assert "second_account_only" not in client.get("/api/repos/demo").text
