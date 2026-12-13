"""AUD-007 persistent store: anonymous sessions, owned conversations, quotas.

SQLite from the standard library.  This is deliberately a single-instance
store: WAL and immediate write transactions make one API process (and basic
local concurrency) safe, but it is not shared multi-instance production
storage.  Raw session tokens and IP addresses are never stored here.
"""
from __future__ import annotations

import os
import sqlite3
import time
import uuid
from pathlib import Path
from typing import Callable, Iterable


SCHEMA_VERSION = 1

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    token_hash TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL,
    expires_at REAL NOT NULL,
    revoked_at REAL
);
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_conversations_session
    ON conversations(session_id, updated_at);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    seq INTEGER NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at REAL NOT NULL,
    UNIQUE (conversation_id, seq)
);
CREATE INDEX IF NOT EXISTS idx_messages_conversation
    ON messages(conversation_id, seq);
CREATE TABLE IF NOT EXISTS quota_usage (
    session_id TEXT NOT NULL REFERENCES sessions(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    window_start INTEGER NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (session_id, kind, window_start)
);
CREATE TABLE IF NOT EXISTS global_usage (
    kind TEXT NOT NULL,
    window_start INTEGER NOT NULL,
    count INTEGER NOT NULL,
    PRIMARY KEY (kind, window_start)
);
"""


def default_db_path() -> str:
    configured = os.environ.get("MAGO_DB_PATH")
    if configured:
        return configured
    # apps/api/data locally; /app/data in the API container.
    return str(Path(__file__).resolve().parents[1] / "data" / "mago.sqlite3")


class SQLiteStore:
    def __init__(self, path: str | None = None,
                 clock: Callable[[], float] = time.time):
        self.path = path or default_db_path()
        self.clock = clock
        if self.path != ":memory:":
            Path(self.path).expanduser().parent.mkdir(parents=True, exist_ok=True)
            self.path = str(Path(self.path).expanduser())
        self._initialise()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 10000")
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute("PRAGMA synchronous = NORMAL")
        return conn

    def _initialise(self) -> None:
        with self._connect() as conn:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"database schema {version} is newer than supported "
                    f"{SCHEMA_VERSION}")
            # executescript manages its own transaction boundaries.
            conn.executescript(
                "BEGIN IMMEDIATE;\n" + _SCHEMA +
                f"\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;")

    def ping(self) -> None:
        """Readiness probe: one short read, no writes, no schema changes."""
        if self.path == ":memory:":
            conn = sqlite3.connect(self.path, timeout=2)
        else:
            uri = Path(self.path).expanduser().resolve().as_uri() + "?mode=ro"
            conn = sqlite3.connect(uri, uri=True, timeout=2)
        try:
            conn.execute("PRAGMA busy_timeout = 2000")
            conn.execute("SELECT 1 FROM sessions LIMIT 1").fetchone()
        finally:
            conn.close()

    # -- sessions ---------------------------------------------------------
    def create_session(self, token_hash: str, ttl_seconds: float) -> dict:
        now = self.clock()
        session = {
            "id": str(uuid.uuid4()),
            "token_hash": token_hash,
            "created_at": now,
            "expires_at": now + ttl_seconds,
            "revoked_at": None,
        }
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                self._cleanup(conn, now)
                conn.execute(
                    "INSERT INTO sessions(id, token_hash, created_at, expires_at) "
                    "VALUES (?, ?, ?, ?)",
                    (session["id"], token_hash, now, session["expires_at"]))
                conn.execute("COMMIT")
            except Exception:
                conn.execute("ROLLBACK")
                raise
        return session

    def session_by_token_hash(self, token_hash: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE token_hash = ?",
                (token_hash,)).fetchone()
        return dict(row) if row else None

    def revoke_session(self, session_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE sessions SET revoked_at = ? WHERE id = ? "
                "AND revoked_at IS NULL", (self.clock(), session_id))

    def _cleanup(self, conn: sqlite3.Connection, now: float) -> int:
        # Expired anonymous identities have no recovery path.  Delete them
        # and, through cascades, their conversations and quota rows rather
        # than retaining inaccessible transcripts indefinitely.  Revoked
        # rows stay until expiry so revocation remains explicit/auditable.
        cur = conn.execute("DELETE FROM sessions WHERE expires_at <= ?", (now,))
        return cur.rowcount

    def cleanup_expired(self) -> int:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                deleted = self._cleanup(conn, self.clock())
                conn.execute("COMMIT")
                return deleted
            except Exception:
                conn.execute("ROLLBACK")
                raise

    # -- quotas -----------------------------------------------------------
    def consume_quotas(
            self, session_id: str,
            quotas: Iterable[tuple[str, int, int]]) -> tuple[bool, int, dict]:
        """Atomically consume all ``(kind, limit, window_seconds)`` quotas.

        Returns ``(allowed, retry_after_seconds, counts)``.  Nothing is
        consumed if any quota is exhausted.  Fixed epoch windows make the
        behaviour deterministic under an injected clock.
        """
        quotas = list(quotas)
        now = self.clock()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                planned = []
                counts = {}
                for kind, limit, window in quotas:
                    if limit <= 0 or window <= 0:
                        raise ValueError("quota limits and windows must be positive")
                    start = int(now // window) * window
                    row = conn.execute(
                        "SELECT count FROM quota_usage WHERE session_id=? "
                        "AND kind=? AND window_start=?",
                        (session_id, kind, start)).fetchone()
                    count = row[0] if row else 0
                    counts[kind] = count
                    if count >= limit:
                        conn.execute("ROLLBACK")
                        return False, max(1, int(start + window - now) + 1), counts
                    planned.append((kind, start, count + 1, window))
                global_counts = {}
                for kind, start, count, _window in planned:
                    conn.execute(
                        "INSERT INTO quota_usage(session_id,kind,window_start,count) "
                        "VALUES (?,?,?,?) ON CONFLICT(session_id,kind,window_start) "
                        "DO UPDATE SET count=excluded.count",
                        (session_id, kind, start, count))
                    counts[kind] = count
                    conn.execute(
                        "INSERT INTO global_usage(kind,window_start,count) "
                        "VALUES (?,?,1) ON CONFLICT(kind,window_start) "
                        "DO UPDATE SET count=count+1", (kind, start))
                    global_counts[kind] = conn.execute(
                        "SELECT count FROM global_usage WHERE kind=? "
                        "AND window_start=?", (kind, start)).fetchone()[0]
                counts["_global"] = global_counts
                conn.execute("COMMIT")
                return True, 0, counts
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def quota_count(self, session_id: str, kind: str, window: int) -> int:
        start = int(self.clock() // window) * window
        with self._connect() as conn:
            row = conn.execute(
                "SELECT count FROM quota_usage WHERE session_id=? AND kind=? "
                "AND window_start=?", (session_id, kind, start)).fetchone()
        return row[0] if row else 0

    # -- conversations ----------------------------------------------------
    def create_conversation(self, session_id: str, title: str) -> str:
        cid, now = str(uuid.uuid4()), self.clock()
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO conversations(id,session_id,title,created_at,updated_at) "
                "VALUES (?,?,?,?,?)", (cid, session_id, title, now, now))
        return cid

    def list_conversations(self, session_id: str) -> list[dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT c.id, COUNT(m.id) AS messages FROM conversations c "
                "LEFT JOIN messages m ON m.conversation_id=c.id "
                "WHERE c.session_id=? GROUP BY c.id ORDER BY c.created_at, c.id",
                (session_id,)).fetchall()
        return [{"id": r["id"], "messages": r["messages"]} for r in rows]

    def get_messages(self, session_id: str, cid: str) -> list[dict] | None:
        with self._connect() as conn:
            owned = conn.execute(
                "SELECT 1 FROM conversations WHERE id=? AND session_id=?",
                (cid, session_id)).fetchone()
            if not owned:
                return None
            rows = conn.execute(
                "SELECT m.role,m.content FROM messages m "
                "JOIN conversations c ON c.id=m.conversation_id "
                "WHERE c.id=? AND c.session_id=? ORDER BY m.seq",
                (cid, session_id)).fetchall()
        return [{"role": r["role"], "content": r["content"]} for r in rows]

    def delete_conversation(self, session_id: str, cid: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM conversations WHERE id=? AND session_id=?",
                (cid, session_id))
        return cur.rowcount == 1

    def append_message(self, session_id: str, cid: str, role: str,
                       content: str) -> int | None:
        now = self.clock()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                owned = conn.execute(
                    "SELECT 1 FROM conversations WHERE id=? AND session_id=?",
                    (cid, session_id)).fetchone()
                if not owned:
                    conn.execute("ROLLBACK")
                    return None
                seq = conn.execute(
                    "SELECT COALESCE(MAX(seq)+1,0) FROM messages "
                    "WHERE conversation_id=?", (cid,)).fetchone()[0]
                cur = conn.execute(
                    "INSERT INTO messages(conversation_id,seq,role,content,created_at) "
                    "VALUES (?,?,?,?,?)", (cid, seq, role, content, now))
                conn.execute(
                    "UPDATE conversations SET updated_at=? WHERE id=? AND session_id=?",
                    (now, cid, session_id))
                conn.execute("COMMIT")
                return int(cur.lastrowid)
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise

    def delete_message(self, session_id: str, cid: str, message_id: int) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM messages WHERE id=? AND conversation_id IN "
                "(SELECT id FROM conversations WHERE id=? AND session_id=?)",
                (message_id, cid, session_id))
        return cur.rowcount == 1

    def rewind(self, session_id: str, cid: str) -> tuple[int, int] | None:
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            try:
                owned = conn.execute(
                    "SELECT 1 FROM conversations WHERE id=? AND session_id=?",
                    (cid, session_id)).fetchone()
                if not owned:
                    conn.execute("ROLLBACK")
                    return None
                rows = conn.execute(
                    "SELECT id,role FROM messages WHERE conversation_id=? "
                    "ORDER BY seq DESC LIMIT 2", (cid,)).fetchall()
                removed = 0
                if rows and rows[0]["role"] == "assistant":
                    conn.execute("DELETE FROM messages WHERE id=?", (rows[0]["id"],))
                    removed += 1
                    rows = rows[1:]
                if rows and rows[0]["role"] == "user":
                    conn.execute("DELETE FROM messages WHERE id=?", (rows[0]["id"],))
                    removed += 1
                count = conn.execute(
                    "SELECT COUNT(*) FROM messages WHERE conversation_id=?",
                    (cid,)).fetchone()[0]
                conn.execute("COMMIT")
                return removed, count
            except Exception:
                if conn.in_transaction:
                    conn.execute("ROLLBACK")
                raise
