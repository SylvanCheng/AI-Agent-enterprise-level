"""Exact cache for policy answers. The key holds everything that can change the answer, also the permissions."""
import hashlib
import json
import sqlite3
from contextlib import closing

from app import store
from app.config import settings
from app.rag import Answer, answer

PROMPT = "answer_v2"


def _key(question: str, groups: set[str]) -> str:
    with closing(store.connect()) as con:
        index_version = con.execute("SELECT group_concat(hash) FROM (SELECT hash FROM docs ORDER BY doc_id)").fetchone()[0]
    parts = [" ".join(question.lower().split()), sorted(groups), index_version, PROMPT, settings.chat_model]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(settings.copilot_db, timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, text TEXT, refused INTEGER, sources TEXT)")
    return con


def cached_answer(question: str, groups: set[str]) -> Answer:
    key = _key(question, groups)
    with closing(connect()) as con, con:
        if row := con.execute("SELECT text, refused, sources FROM cache WHERE key = ?", (key,)).fetchone():
            return Answer(row[0], bool(row[1]), json.loads(row[2]))
        found = answer(question, groups, prompt=PROMPT)
        con.execute("INSERT OR REPLACE INTO cache VALUES (?,?,?,?)",
                    (key, found.text, found.refused, json.dumps(found.sources)))
    return found
