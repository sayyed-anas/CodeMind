"""Password authentication, session revocation and same-origin request validation."""

import hashlib
import os
import re
import secrets
import time
from collections import defaultdict, deque
from threading import Lock, BoundedSemaphore
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from . import store, demo

router = APIRouter(prefix="/api/auth")
LIFETIME = 12 * 60 * 60
COOKIE = "cm_session"
attempts = defaultdict(deque)
lock = Lock()
capacity = BoundedSemaphore(2)


def throttle(request, kind):
    address = request.client.host if request.client else "unknown"
    limit = 10 if kind == "register" else 25
    now = time.monotonic()
    with lock:
        for key in list(attempts):
            if not attempts[key] or attempts[key][-1] < now - 300:
                del attempts[key]
        bucket = attempts[address, kind]
        while bucket and bucket[0] < now - 300:
            bucket.popleft()
        if len(bucket) >= limit:
            raise HTTPException(429, "Too many attempts. Try again in five minutes.")
        bucket.append(now)


def password_digest(password, salt):
    with capacity:
        return hashlib.scrypt(
            password.encode("utf8"),
            salt=bytes.fromhex(salt),
            n=2**15,
            r=8,
            p=3,
            dklen=32,
            maxmem=64 * 1024**2,
        ).hex()


def token_digest(request):
    raw = request.cookies.get(COOKIE, "")
    return hashlib.sha256(raw.encode()).hexdigest()


def session(request):
    if not request.cookies.get(COOKIE):
        return None
    with store.engine.connect() as db:
        row = (
            db.execute(
                text("""SELECT u.id,u.username,s.csrf,s.expires FROM cm_sessions s
                 JOIN cm_users u ON s.owner=u.id WHERE s.digest=:token AND s.expires>:now"""),
                dict(token=token_digest(request), now=int(time.time())),
            )
            .mappings()
            .first()
        )
    return dict(row) if row else None


def current(request: Request):
    user = session(request)
    if not user:
        raise HTTPException(401, "Your session has ended. Sign in again.")
    # Pin every request, including reads, to the active tab's session.
    supplied = request.headers.get("x-cm-session", "")
    if not secrets.compare_digest(supplied.encode(), user["csrf"].encode()):
        raise HTTPException(403, "Session changed. Reload and sign in again.")
    return user["id"]


def issue(request, response, user):
    token = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(32)
    now = int(time.time())
    with store.engine.begin() as db:
        db.execute(
            text("DELETE FROM cm_sessions WHERE digest=:old OR expires<=:now"),
            dict(old=token_digest(request), now=now),
        )
        db.execute(
            text(
                "INSERT INTO cm_sessions(digest,owner,csrf,expires) VALUES (:digest,:owner,:csrf,:expires)"
            ),
            dict(
                digest=hashlib.sha256(token.encode()).hexdigest(),
                owner=user["id"],
                csrf=csrf,
                expires=now + LIFETIME,
            ),
        )
    secure = request.url.scheme == "https" or os.getenv("COOKIE_SECURE") == "1"
    response.set_cookie(
        COOKIE,
        token,
        max_age=LIFETIME,
        path="/",
        secure=secure,
        httponly=True,
        samesite="strict",
    )
    return dict(
        id=user["id"], username=user["username"], csrf=csrf, expires=now + LIFETIME
    )


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32)
    password: str = Field(min_length=12, max_length=256)
    invite: str = Field(default="", max_length=256)


def username(value):
    if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_.-]{2,31}", value):
        raise HTTPException(
            422,
            "Use 3–32 letters, digits, dots, dashes or underscores. Start with a letter or number.",
        )
    return value.lower()


@router.get("/session")
def who(request: Request):
    return {"user": session(request), "invite": bool(os.getenv("REGISTRATION_CODE"))}


@router.post("/register")
def register(payload: Credentials, request: Request, response: Response):
    throttle(request, "register")
    expected = os.getenv("REGISTRATION_CODE")
    if expected and not secrets.compare_digest(
        expected.encode(), payload.invite.encode()
    ):
        raise HTTPException(403, "Check your invitation code.")
    name = username(payload.username)
    if not payload.password.strip():
        raise HTTPException(422, "Choose a password containing non-space characters.")
    salt = secrets.token_hex(16)
    row = dict(
        id=uuid4().hex,
        username=name,
        password_hash=salt + ":" + password_digest(payload.password, salt),
    )
    try:
        with store.engine.begin() as db:
            db.execute(
                text(
                    "INSERT INTO cm_users(id,username,password_hash) VALUES (:id,:username,:password_hash)"
                ),
                row,
            )
            demo.initialize(row["id"], db)
    except IntegrityError:
        raise HTTPException(409, "Choose a different username.")
    return issue(request, response, row)


@router.post("/login")
def login(payload: Credentials, request: Request, response: Response):
    throttle(request, "login")
    with store.engine.connect() as db:
        user = (
            db.execute(
                text("SELECT * FROM cm_users WHERE username=:username"),
                dict(username=username(payload.username)),
            )
            .mappings()
            .first()
        )
    salt, digest = user["password_hash"].split(":") if user else ("00" * 16, "00" * 32)
    valid = secrets.compare_digest(password_digest(payload.password, salt), digest)
    if not user or not valid:
        raise HTTPException(401, "Incorrect username or password.")
    return issue(request, response, user)


@router.post("/logout")
def logout(request: Request, response: Response):
    current(request)
    with store.engine.begin() as db:
        db.execute(
            text("DELETE FROM cm_sessions WHERE digest=:token"),
            dict(token=token_digest(request)),
        )
    response.delete_cookie(
        COOKIE,
        path="/",
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https" or os.getenv("COOKIE_SECURE") == "1",
    )
    return {"ok": True}
