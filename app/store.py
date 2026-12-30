"""Our small "vector database": one SQLite table. In production this would be PostgreSQL + pgvector."""
import hashlib
import sqlite3
from contextlib import closing

import numpy as np

from app.chunking import Chunk, chunk_document, parse
from app.config import settings
from app.embeddings import embed

SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (doc_id TEXT PRIMARY KEY, hash TEXT);
CREATE TABLE IF NOT EXISTS chunks (
    id TEXT PRIMARY KEY, doc_id TEXT, grp TEXT, title TEXT, text TEXT, vector BLOB);
"""


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(settings.copilot_db, timeout=10)
    con.executescript(SCHEMA)
    return con


def upsert(doc_id: str, raw: str) -> str:
    """Index one document. Unchanged files cost nothing; changed files are replaced in one transaction."""
    if parse(raw)[0]["status"] != "current":
        return "archived, removed" if delete(doc_id) else "archived, skipped"
    digest = hashlib.sha256(f"{settings.embed_model}\n{raw}".encode()).hexdigest()
    with closing(connect()) as con:
        if con.execute("SELECT 1 FROM docs WHERE doc_id = ? AND hash = ?", (doc_id, digest)).fetchone():
            return "unchanged"
        chunks = chunk_document(doc_id, raw)
        vectors = embed([c.text for c in chunks])
        with con:  # transaction: readers see the old version or the new one, never a mix
            con.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            con.executemany("INSERT INTO chunks VALUES (?,?,?,?,?,?)",
                            [(c.id, c.doc_id, c.group, c.title, c.text, v.tobytes())
                             for c, v in zip(chunks, vectors)])
            con.execute("INSERT OR REPLACE INTO docs VALUES (?,?)", (doc_id, digest))
    return f"indexed, {len(chunks)} chunks"


def delete(doc_id: str) -> bool:
    with closing(connect()) as con, con:
        con.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
        return con.execute("DELETE FROM docs WHERE doc_id = ?", (doc_id,)).rowcount > 0


def doc_ids() -> set[str]:
    with closing(connect()) as con:
        return {row[0] for row in con.execute("SELECT doc_id FROM docs")}


def load(groups: set[str]) -> tuple[list[Chunk], np.ndarray]:
    """Load only the chunks these groups may read. The filter runs BEFORE any ranking."""
    marks = ",".join("?" * len(groups))
    with closing(connect()) as con:
        rows = con.execute(f"SELECT id, doc_id, grp, title, text, vector FROM chunks WHERE grp IN ({marks})",
                           sorted(groups)).fetchall()
    vectors = np.array([np.frombuffer(r[5], dtype=np.float32) for r in rows])
    return [Chunk(*r[:5]) for r in rows], vectors
