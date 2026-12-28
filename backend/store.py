"""Owner-scoped SQL records. Older single-user tables are never read by the app."""

import json
import os
import time
import zlib
from functools import lru_cache
from uuid import uuid4

from sqlalchemy import create_engine, text, event
from .search import ROOT, Index

SERVERLESS = os.getenv("CODEMIND_SERVERLESS") == "1"
url = os.getenv("DATABASE_URL", "").strip()
for prefix in ("postgres://", "postgresql://"):
    if url.startswith(prefix):
        url = "postgresql+psycopg://" + url[len(prefix):]
        break
if SERVERLESS and not url.startswith("postgresql+psycopg://"):
    raise RuntimeError("Set DATABASE_URL to the Neon PostgreSQL connection string in Vercel and redeploy.")
if not url:
    (ROOT / "data").mkdir(exist_ok=True)
    url = "sqlite:///" + str(ROOT / "data/codemind.db")
options = {}
if url.startswith("postgresql+psycopg://"):
    options = dict(
        pool_pre_ping=True, pool_size=2, max_overflow=2, pool_timeout=15,
        connect_args={"connect_timeout": 15, "prepare_threshold": None},
    )
engine = create_engine(url, **options)
if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=10000")


def initialize():
    binary = "BYTEA" if engine.dialect.name == "postgresql" else "BLOB"
    schema = [
        """CREATE TABLE IF NOT EXISTS cm_users (
            id TEXT PRIMARY KEY, username TEXT UNIQUE NOT NULL, password_hash TEXT NOT NULL)""",
        """CREATE TABLE IF NOT EXISTS cm_sessions (
            digest TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES cm_users(id) ON DELETE CASCADE,
            csrf TEXT NOT NULL, expires BIGINT NOT NULL)""",
        f"""CREATE TABLE IF NOT EXISTS cm_repos (
            owner TEXT NOT NULL REFERENCES cm_users(id) ON DELETE CASCADE,
            id TEXT NOT NULL, revision TEXT NOT NULL, info TEXT NOT NULL, snapshot {binary} NOT NULL,
            PRIMARY KEY (owner,id))""",
        """CREATE TABLE IF NOT EXISTS cm_chats (
            owner TEXT NOT NULL, repo TEXT NOT NULL, id TEXT NOT NULL, history TEXT NOT NULL,
            updated DOUBLE PRECISION NOT NULL, PRIMARY KEY (owner,repo,id),
            FOREIGN KEY (owner,repo) REFERENCES cm_repos(owner,id) ON DELETE CASCADE)""",
        """CREATE TABLE IF NOT EXISTS cm_repo_views (
            owner TEXT NOT NULL, repo TEXT NOT NULL, revision TEXT NOT NULL,
            metadata TEXT NOT NULL, PRIMARY KEY (owner,repo),
            FOREIGN KEY (owner,repo) REFERENCES cm_repos(owner,id) ON DELETE CASCADE)""",
        """CREATE INDEX IF NOT EXISTS cm_recent_chats
            ON cm_chats(owner, repo, updated DESC, id)""",
        """CREATE TABLE IF NOT EXISTS cm_import_status (
            owner TEXT NOT NULL REFERENCES cm_users(id) ON DELETE CASCADE,
            job TEXT NOT NULL, payload TEXT NOT NULL, updated BIGINT NOT NULL,
            PRIMARY KEY (owner,job))""",
        """CREATE INDEX IF NOT EXISTS cm_import_expiry ON cm_import_status(updated)""",
        """CREATE TABLE IF NOT EXISTS cm_migrated (
            old_id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES cm_users(id))""",
    ]
    with engine.begin() as db:
        if engine.dialect.name == "postgresql":
            # Avoid a lock and a sequence of DDL round trips on every cold start.
            names = ("cm_users", "cm_sessions", "cm_repos", "cm_chats",
                     "cm_repo_views", "cm_recent_chats", "cm_migrated",
                     "cm_import_status", "cm_import_expiry")
            check = " AND ".join(f"to_regclass('{name}') IS NOT NULL" for name in names)
            if db.execute(text("SELECT " + check)).scalar():
                return
            # Serialize first-run table creation across concurrent cold starts.
            db.execute(text("SELECT pg_advisory_xact_lock(7815319002)"))
        for statement in schema:
            db.execute(text(statement))


IMPORT_STATUS_TTL = 3600


def begin_import(owner, job):
    """Reserve an account-scoped ID before starting synchronous serverless work."""
    now = int(time.time())
    with engine.begin() as db:
        db.execute(text("DELETE FROM cm_import_status WHERE updated < :cutoff"),
                   {"cutoff": now - IMPORT_STATUS_TTL})
        inserted = db.execute(text("""
            INSERT INTO cm_import_status(owner,job,payload,updated)
            VALUES (:owner,:job,:payload,:now)
            ON CONFLICT(owner,job) DO NOTHING RETURNING job
        """), dict(owner=owner, job=job, now=now,
                   payload=json.dumps(dict(message="Starting import", percent=0))))
        return inserted.scalar() is not None


def set_import_status(owner, job, event):
    # Commit separately so other function instances can read each checkpoint.
    with engine.begin() as db:
        db.execute(text("""
            UPDATE cm_import_status SET payload=:payload, updated=:now
            WHERE owner=:owner AND job=:job
        """), dict(owner=owner, job=job, payload=json.dumps(event), now=int(time.time())))


def import_status(owner, job):
    with engine.connect() as db:
        payload = db.execute(text("""
            SELECT payload FROM cm_import_status
            WHERE owner=:owner AND job=:job AND updated>=:cutoff
        """), dict(owner=owner, job=job, cutoff=int(time.time()) - IMPORT_STATUS_TTL)).scalar()
    return json.loads(payload) if payload is not None else None


def overview_data(d):
    # Only fields required by the explorer, graph and settings. Never store
    # source bodies or numerical embeddings in this compact projection.
    return dict(
        files={p: len(body.encode()) for p, body in d["files"].items()},
        symbols=[
            {k: c[k] for k in ("path", "start", "end", "symbol")}
            for c in d["chunks"] if c["symbol"]
        ],
        edges=d["edges"], chunks=len(d["chunks"]),
        reused=d["reused"], embedded=d["embedded"],
    )


def _save_view(db, owner, repo, rev, view):
    # A read of a pre-upgrade snapshot must not overwrite a newer revision.
    db.execute(text("""
        INSERT INTO cm_repo_views(owner,repo,revision,metadata)
        SELECT owner,id,revision,:metadata FROM cm_repos
        WHERE owner=:owner AND id=:repo AND revision=:rev
        ON CONFLICT(owner,repo) DO UPDATE SET
        revision=excluded.revision, metadata=excluded.metadata
    """), dict(owner=owner, repo=repo, rev=rev,
               metadata=json.dumps(view, separators=(",", ":"))))


def workspace(owner, repo):
    """Load the file inventory, chat list and latest chat in one round trip."""
    # Both expressions run on the database, so older transcripts and their
    # quoted source excerpts never have to cross the network to list titles.
    title = ("CAST(history AS json) ->> 'title'" if engine.dialect.name == "postgresql"
             else "json_extract(history, '$.title')")
    query = text(f"""
        SELECT 0 AS kind, r.revision AS ident, v.metadata AS payload, 0 AS stamp
        FROM cm_repos r LEFT JOIN cm_repo_views v
          ON v.owner=r.owner AND v.repo=r.id AND v.revision=r.revision
        WHERE r.owner=:owner AND r.id=:repo
        UNION ALL
        SELECT 1 AS kind, id AS ident,
          CASE WHEN id=(SELECT id FROM cm_chats
              WHERE owner=:owner AND repo=:repo ORDER BY updated DESC,id LIMIT 1)
            THEN history ELSE {title} END AS payload, updated AS stamp
        FROM cm_chats WHERE owner=:owner AND repo=:repo
        ORDER BY kind, stamp DESC, ident
    """)
    with engine.connect() as db:
        rows = db.execute(query, dict(owner=owner, repo=repo)).all()
    if not rows or rows[0].kind != 0:
        return None
    _, rev, metadata, _ = rows[0]
    if metadata is None:
        # Existing projects are upgraded only on first open. No re-embedding.
        view = overview_data(data(owner, repo, rev))
        with engine.begin() as db:
            _save_view(db, owner, repo, rev, view)
    else:
        view = json.loads(metadata)
    chat_list = [
        json.loads(row.payload) if pos == 0 else
        {"id": row.ident, "title": row.payload or "Conversation"}
        for pos, row in enumerate(rows[1:])
    ]
    return dict(revision=rev, **view, chats=chat_list)


def chat_by_id(owner, repo, cid):
    if not cid:
        return None
    with engine.connect() as db:
        raw = db.execute(text("""SELECT history FROM cm_chats
            WHERE owner=:owner AND repo=:repo AND id=:cid"""),
            dict(owner=owner, repo=repo, cid=cid)).scalar()
    return json.loads(raw) if raw is not None else None


def save(owner, info, data, db=None):
    row = dict(
        owner=owner,
        id=info["id"],
        revision=uuid4().hex,
        info=json.dumps(info),
        snapshot=zlib.compress(json.dumps(data).encode(), 2),
    )
    statement = text("""INSERT INTO cm_repos(owner,id,revision,info,snapshot)
            VALUES (:owner,:id,:revision,:info,:snapshot)
            ON CONFLICT(owner,id) DO UPDATE SET revision=:revision,info=:info,snapshot=:snapshot""")
    view = overview_data(data)

    def persist(tx):
        tx.execute(statement, row)
        _save_view(tx, owner, info["id"], row["revision"], view)

    if db is not None:
        persist(db)
    else:
        with engine.begin() as tx:
            persist(tx)
    return row["revision"]


def repos(owner):
    with engine.connect() as db:
        return [
            json.loads(i)
            for i in db.execute(
                text(
                    "SELECT info FROM cm_repos WHERE owner=:owner ORDER BY CASE WHEN id='demo' THEN 0 ELSE 1 END,id"
                ),
                dict(owner=owner),
            ).scalars()
        ]


def revision(owner, repo):
    with engine.connect() as db:
        return db.execute(
            text("SELECT revision FROM cm_repos WHERE owner=:owner AND id=:repo"),
            dict(owner=owner, repo=repo),
        ).scalar()


@lru_cache(4)
def data(owner, repo, rev):
    with engine.connect() as db:
        blob = db.execute(
            text(
                "SELECT snapshot FROM cm_repos WHERE owner=:owner AND id=:repo AND revision=:rev"
            ),
            dict(owner=owner, repo=repo, rev=rev),
        ).scalar()
    if blob is None:
        raise KeyError(repo)
    return json.loads(zlib.decompress(blob))


@lru_cache(3)
def index(owner, repo, rev):
    return Index(data(owner, repo, rev))


def chats(owner, repo):
    with engine.connect() as db:
        return [
            json.loads(i)
            for i in db.execute(
                text(
                    "SELECT history FROM cm_chats WHERE owner=:owner AND repo=:repo ORDER BY updated DESC"
                ),
                dict(owner=owner, repo=repo),
            ).scalars()
        ]


def write_chat(owner, repo, chat, updated, db=None):
    row = dict(
        owner=owner, repo=repo, id=chat["id"], history=json.dumps(chat), updated=updated
    )
    statement = text("""INSERT INTO cm_chats(owner,repo,id,history,updated)
            VALUES (:owner,:repo,:id,:history,:updated)
            ON CONFLICT(owner,repo,id) DO UPDATE SET history=:history, updated=:updated""")
    if db is not None:
        db.execute(statement, row)
    else:
        with engine.begin() as tx:
            tx.execute(statement, row)


def delete(owner, repo, chat=None):
    with engine.begin() as db:
        if chat is not None:
            result = db.execute(
                text(
                    "DELETE FROM cm_chats WHERE owner=:owner AND repo=:repo AND id=:chat"
                ),
                dict(owner=owner, repo=repo, chat=chat),
            )
        else:
            result = db.execute(
                text("DELETE FROM cm_repos WHERE owner=:owner AND id=:repo"),
                dict(owner=owner, repo=repo),
            )
            index.cache_clear()
            data.cache_clear()
        return result.rowcount > 0
