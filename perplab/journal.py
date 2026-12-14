"""One writer per replay. The original digest must be held separately to detect truncation."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from .ledger import Books


def encode(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value) -> str:
    return hashlib.sha256(encode(value).encode()).hexdigest()


def open_journal(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, isolation_level="IMMEDIATE")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("""CREATE TABLE IF NOT EXISTS events(
        seq INTEGER PRIMARY KEY, eid TEXT NOT NULL UNIQUE, payload TEXT NOT NULL,
        parent TEXT NOT NULL, link TEXT NOT NULL)""")
    try:
        replay(db)
    except Exception:
        db.close()
        raise
    return db


def append(db: sqlite3.Connection, eid: str, event: dict) -> bool:
    raw = encode(event)
    if not eid:
        raise ValueError("Event identity required")
    with db:
        db.execute("BEGIN IMMEDIATE")
        old = db.execute("SELECT payload FROM events WHERE eid=?", (eid,)).fetchone()
        if old:
            if old[0] != raw:
                raise ValueError("Conflicting duplicate")
            return False
        head = db.execute(
            "SELECT seq,link FROM events ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        seq, parent = (head[0] + 1, head[1]) if head else (1, "")
        link = digest([seq, eid, event, parent])
        db.execute(
            "INSERT INTO events VALUES(?,?,?,?,?)", (seq, eid, raw, parent, link)
        )
    return True


def replay(
    db: sqlite3.Connection, expected_head: str | None = None
) -> tuple[Books, str]:
    books, last = Books(), ""
    rows = db.execute("SELECT seq,eid,payload,parent,link FROM events ORDER BY seq")
    for number, (seq, eid, raw, parent, link) in enumerate(rows, 1):
        event = json.loads(raw)
        if seq != number or parent != last or digest([seq, eid, event, last]) != link:
            raise ValueError("Event chain mismatch")
        books.post(event)
        last = link
    if expected_head is not None and last != expected_head:
        raise ValueError("Unexpected journal head")
    return books, last


def verify_backup(
    db: sqlite3.Connection, destination: Path, expected_head: str
) -> Books:
    destination = destination.absolute()
    destination.touch(exist_ok=False)
    with closing(sqlite3.connect(destination)) as copy:
        db.backup(copy)
    with closing(
        sqlite3.connect(destination.as_uri() + "?mode=ro", uri=True)
    ) as restored:
        books, _ = replay(restored, expected_head)
    return books
