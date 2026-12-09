"""SQLite key-value cache with TTL and persistent counters (survives restarts)."""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any


class SqliteCache:
    def __init__(self, path: str | Path, clock: Callable[[], float] = time.time):
        self._clock = clock
        self._lock = threading.Lock()
        self._db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v BLOB NOT NULL, expires REAL NOT NULL)")
        self._db.execute("CREATE TABLE IF NOT EXISTS counters (name TEXT PRIMARY KEY, n INTEGER NOT NULL)")

    def get(self, key: str) -> bytes | None:
        with self._lock:
            row = self._db.execute("SELECT v, expires FROM kv WHERE k = ?", (key,)).fetchone()
        if row is None or row[1] < self._clock():
            return None
        return bytes(row[0])

    def set(self, key: str, value: bytes, ttl_s: int) -> None:
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO kv (k, v, expires) VALUES (?, ?, ?)", (key, value, self._clock() + ttl_s))

    def get_json(self, key: str) -> Any | None:
        raw = self.get(key)
        return None if raw is None else json.loads(raw)

    def set_json(self, key: str, obj: Any, ttl_s: int) -> None:
        self.set(key, json.dumps(obj).encode(), ttl_s)

    def incr(self, name: str, by: int = 1) -> int:
        with self._lock:
            self._db.execute(
                "INSERT INTO counters (name, n) VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET n = n + excluded.n", (name, by)
            )
            return int(self._db.execute("SELECT n FROM counters WHERE name = ?", (name,)).fetchone()[0])

    def get_counter(self, name: str) -> int:
        with self._lock:
            row = self._db.execute("SELECT n FROM counters WHERE name = ?", (name,)).fetchone()
        return int(row[0]) if row else 0
