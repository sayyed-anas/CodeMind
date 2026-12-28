"""Server-only recovery for a pre-account CodeMind database. Run with server stopped."""

import argparse
import json
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from sqlalchemy import inspect, text

load_dotenv(Path(__file__).resolve().parent / ".env")
from backend import store


def assign(repo, username, include_chats=False):
    """Copy an explicitly verified legacy project once. Never infer an owner."""
    if repo == "demo" or not repo:
        raise ValueError("The public sample is recreated separately for each account.")
    with store.engine.begin() as db:
        owner = db.execute(
            text("SELECT id FROM cm_users WHERE username=:name"),
            dict(name=username.lower()),
        ).scalar()
        if not owner:
            raise ValueError("Register that account first.")
        if db.execute(
            text("SELECT owner FROM cm_migrated WHERE old_id=:repo"), dict(repo=repo)
        ).scalar():
            raise ValueError("Already migrated. No changes made.")
        record = (
            db.execute(
                text("SELECT id,revision,info,snapshot FROM repos WHERE id=:repo"),
                dict(repo=repo),
            )
            .mappings()
            .first()
        )
        if not record:
            raise ValueError("No such earlier repository.")
        info = json.loads(record["info"])
        rid = uuid4().hex
        info["id"] = rid
        db.execute(
            text("""INSERT INTO cm_repos(owner,id,revision,info,snapshot)
                    VALUES (:owner,:rid,:rev,:info,:snapshot)"""),
            dict(
                owner=owner,
                rid=rid,
                rev=record["revision"],
                info=json.dumps(info),
                snapshot=record["snapshot"],
            ),
        )
        if include_chats:
            rows = db.execute(
                text("SELECT history,updated FROM conversations WHERE repo=:repo"),
                dict(repo=repo),
            ).all()
            for history, updated in rows:
                store.write_chat(owner, rid, json.loads(history), updated, db=db)
        db.execute(
            text("INSERT INTO cm_migrated(old_id,owner) VALUES (:repo,:owner)"),
            dict(repo=repo, owner=owner),
        )
    return rid


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", help="ID printed by running without options")
    p.add_argument("--user", help="Verified recipient username")
    p.add_argument(
        "--include-chats",
        action="store_true",
        help="Use only if all earlier chats belong to that account",
    )
    args = p.parse_args()
    if not inspect(store.engine).has_table("repos"):
        print("No pre-account repositories in this database.")
        return
    store.initialize()
    if args.repo or args.user or args.include_chats:
        if not (args.repo and args.user):
            p.error("Specify --repo and --user together.")
        try:
            new_id = assign(args.repo, args.user, args.include_chats)
        except ValueError as exc:
            p.error(str(exc))
        print(f"Copied to {args.user} as {new_id}. Original retained.")
    else:
        with store.engine.connect() as db:
            rows = db.execute(
                text("""SELECT r.id,r.info FROM repos r
                LEFT JOIN cm_migrated m ON m.old_id=r.id WHERE r.id!='demo' AND m.old_id IS NULL""")
            ).all()
        for rid, info in rows:
            print(rid, json.dumps(json.loads(info)["name"]))
        if not rows:
            print("No unassigned projects.")
        else:
            print(
                "Verify ownership first. Use --repo ID --user USERNAME to copy one project without old chats."
            )


if __name__ == "__main__":
    main()
