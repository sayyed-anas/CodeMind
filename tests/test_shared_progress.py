"""Integration checks for independent progress reads while the import POST runs."""
from concurrent.futures import ThreadPoolExecutor
import threading
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from test_app import app, archive, register, always_offline
from backend import main, store


@pytest.fixture(scope="module")
def client():
    with TestClient(app, client=("shared-tests", 50001)) as c:
        register(c, "shared-progress-test")
        yield c


@pytest.fixture(autouse=True)
def serverless(monkeypatch):
    monkeypatch.setattr(store, "SERVERLESS", True)


def submit(client, job, body=None):
    if body is None:
        body = archive({"demo.py": "def marker(): return 1"})
    return client.post(
        "/api/import", data={"progress_id": job},
        files={"archive": ("example.zip", body)},
    )


def test_live_progress_is_visible_to_owner_only(client, monkeypatch):
    assert client.get("/api/health").json()["import_progress"] == "shared-v2"
    assert client.get("/api/repos").json()["shared_progress"] is True
    job = uuid4().hex
    path = "/api/jobs/" + job
    original = main.build
    entered, release = threading.Event(), threading.Event()

    def hold(files, old, report):
        report("Embedding 1 of 1 chunks", 15)
        entered.set()
        assert release.wait(15)
        return original(files, old, report)

    monkeypatch.setattr(main, "build", hold)
    with TestClient(app, client=("shared-tests", 50002)) as other:
        register(other, "shared-progress-other")
        with ThreadPoolExecutor(1) as executor:
            response = executor.submit(submit, client, job)
            try:
                assert entered.wait(10)
                assert not response.done()
                checkpoint = client.get(path)
                assert checkpoint.json()["percent"] == 15
                assert checkpoint.headers["cache-control"] == "private, no-store"
                assert other.get(path).status_code == 404
                assert submit(client, job).status_code == 409
            finally:
                release.set()
            result = response.result(timeout=20)
        assert result.status_code == 200
        assert result.json()["percent"] == 100
        assert client.get(path).json() == result.json()
        assert other.get(path).status_code == 404


def test_bad_archive_publishes_failure(client):
    job = uuid4().hex
    result = submit(client, job, b"broken")
    assert result.status_code == 400
    assert client.get("/api/jobs/" + job).json() == {"error": result.json()["detail"]}
    assert submit(client, "bad-id").status_code == 422


def test_stale_status_expires(client):
    job = uuid4().hex
    assert submit(client, job).status_code == 200
    with store.engine.begin() as db:
        db.execute(text("UPDATE cm_import_status SET updated=0 WHERE job=:job"), {"job": job})
    assert client.get("/api/jobs/" + job).status_code == 404
    assert submit(client, job).status_code == 200


def test_local_and_serverless_upload_limits_are_unchanged(client):
    assert main.ingest.MAX_ZIP == 15 * 1024**2
    assert submit(client, uuid4().hex, b"x" * (4 * 1024**2 + 1)).status_code == 413
