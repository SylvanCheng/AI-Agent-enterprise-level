"""Conversation storage. The model is stateless, so we keep the history."""
import sqlite3
import uuid
from contextlib import closing

from app.config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (id TEXT PRIMARY KEY, user TEXT);
CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY, conversation_id TEXT, role TEXT, content TEXT, feedback INTEGER,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP);
"""


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(settings.copilot_db, timeout=10)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def create(user: str) -> str:
    cid = uuid.uuid4().hex
    with closing(connect()) as con, con:
        con.execute("INSERT INTO conversations VALUES (?,?)", (cid, user))
    return cid


def belongs_to(cid: str, user: str) -> bool:
    with closing(connect()) as con:
        return con.execute("SELECT 1 FROM conversations WHERE id = ? AND user = ?", (cid, user)).fetchone() is not None


def add(cid: str, role: str, content: str) -> str:
    mid = uuid.uuid4().hex
    with closing(connect()) as con, con:
        con.execute("INSERT INTO messages (id, conversation_id, role, content) VALUES (?,?,?,?)",
                    (mid, cid, role, content))
    return mid


def history(cid: str) -> list[dict]:
    with closing(connect()) as con:
        rows = con.execute("SELECT id, role, content FROM messages WHERE conversation_id = ? ORDER BY rowid", (cid,))
        return [dict(r) for r in rows]


def set_feedback(mid: str, user: str, value: int) -> bool:
    with closing(connect()) as con, con:
        return con.execute("UPDATE messages SET feedback = ? WHERE id = ? AND role = 'assistant' AND conversation_id IN "
                           "(SELECT id FROM conversations WHERE user = ?)", (value, mid, user)).rowcount > 0
