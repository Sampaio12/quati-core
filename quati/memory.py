"""Persistent memory for the agent (SQLite, standard library only).

Two stores:
- facts: durable key/value facts with a source and a timestamp.
- episodes: an append-only log of what the agent did and learned.

Memory never stores secrets: values that look like credentials
(API keys, tokens, passwords) are rejected on write.
"""

from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

_SECRET_HINTS = re.compile(
    r"(api[_-]?key|token|password|passwd|secret|private[_-]?key|bearer)",
    re.IGNORECASE,
)

_SCHEMA = """
CREATE TABLE IF NOT EXISTS facts (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    source TEXT NOT NULL DEFAULT 'user',
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS episodes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    summary TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL
);
"""


class Memory:
    def __init__(self, path: str | Path = ":memory:"):
        self.path = str(path)
        self.conn = sqlite3.connect(self.path)
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # -- facts ---------------------------------------------------------
    def remember(self, key: str, value: str, source: str = "user") -> None:
        key = key.strip()
        value = value.strip()
        if not key:
            raise ValueError("fact key must not be empty")
        if _SECRET_HINTS.search(key) or _SECRET_HINTS.search(value):
            raise ValueError("refusing to store a value that looks like a secret")
        self.conn.execute(
            "INSERT INTO facts(key, value, source, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value, "
            "source=excluded.source, updated_at=excluded.updated_at",
            (key, value, source, time.time()),
        )
        self.conn.commit()

    def recall(self, key: str) -> str | None:
        row = self.conn.execute(
            "SELECT value FROM facts WHERE key = ?", (key.strip(),)
        ).fetchone()
        return row[0] if row else None

    def forget(self, key: str) -> bool:
        cur = self.conn.execute("DELETE FROM facts WHERE key = ?", (key.strip(),))
        self.conn.commit()
        return cur.rowcount > 0

    def all_facts(self) -> dict[str, str]:
        rows = self.conn.execute("SELECT key, value FROM facts ORDER BY key").fetchall()
        return {k: v for k, v in rows}

    # -- episodes ------------------------------------------------------
    def log_episode(self, kind: str, summary: str, detail: dict | None = None) -> int:
        cur = self.conn.execute(
            "INSERT INTO episodes(kind, summary, detail, created_at) "
            "VALUES (?, ?, ?, ?)",
            (kind, summary, json.dumps(detail or {}), time.time()),
        )
        self.conn.commit()
        return cur.lastrowid

    def recent_episodes(self, limit: int = 10) -> list[dict]:
        rows = self.conn.execute(
            "SELECT id, kind, summary, detail, created_at FROM episodes "
            "ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [
            {
                "id": r[0],
                "kind": r[1],
                "summary": r[2],
                "detail": json.loads(r[3]),
                "created_at": r[4],
            }
            for r in rows
        ]
