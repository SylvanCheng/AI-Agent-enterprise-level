"""One trace per user question: every model call and tool call with time, tokens and versions."""
import json
import sqlite3
import time
import uuid
from contextlib import closing, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field

from app.config import settings
from app.guards import redact

# Example prices in euros per 1 million tokens. A local model costs no tokens, but we want to see the budget.
PRICE_IN, PRICE_OUT = 0.40, 1.60

SCHEMA = """CREATE TABLE IF NOT EXISTS traces (
    id TEXT PRIMARY KEY, message_id TEXT, user TEXT, question TEXT, answer TEXT, status TEXT, model TEXT,
    seconds REAL, tokens_in INTEGER, tokens_out INTEGER, cost REAL, spans TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP)"""


@dataclass
class Trace:
    user: str
    question: str
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    started: float = field(default_factory=time.perf_counter)
    spans: list[dict] = field(default_factory=list)


current: ContextVar[Trace | None] = ContextVar("current_trace", default=None)


@contextmanager
def span(name: str, **data):
    """with span("llm", model="x") as s: ...  The caller can add results: s["tokens_in"] = 12"""
    record = {"name": name, **data}
    start = time.perf_counter()
    try:
        yield record
    except Exception as error:
        record["error"] = repr(error)[:200]
        raise
    finally:
        record["seconds"] = round(time.perf_counter() - start, 3)
        if trace := current.get():
            trace.spans.append(record)


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(settings.copilot_db, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute(SCHEMA)
    return con


def save(trace: Trace, answer: str, status: str, message_id: str | None = None) -> None:
    tokens_in = sum(s.get("tokens_in", 0) for s in trace.spans)
    tokens_out = sum(s.get("tokens_out", 0) for s in trace.spans)
    cost = (tokens_in * PRICE_IN + tokens_out * PRICE_OUT) / 1_000_000
    question, answer, spans = (redact(text, {}) for text in (trace.question, answer, json.dumps(trace.spans)))
    with closing(connect()) as con, con:
        con.execute("INSERT INTO traces (id, message_id, user, question, answer, status, model, seconds, tokens_in, "
                    "tokens_out, cost, spans) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                    (trace.id, message_id, trace.user, question, answer, status, settings.chat_model,
                     time.perf_counter() - trace.started, tokens_in, tokens_out, cost, spans))
