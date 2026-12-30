"""Shared test setup: temporary databases, fake embeddings, fake model. Tests need no LLM and no network."""
import importlib.util
import re
import shutil
import zlib
from types import SimpleNamespace

import numpy as np
import pytest

from app import retrieval, store
from app.config import ROOT, settings


def fake_embed(texts: list[str], is_query: bool = False) -> np.ndarray:
    """Same words -> similar vectors. Good enough to test our logic, and always the same result."""
    out = np.full((len(texts), 256), 1e-6, dtype=np.float32)
    for row, text in zip(out, texts):
        for word in re.findall(r"\w+", text.lower()):
            row[zlib.crc32(word.encode()) % 256] += 1
    return out / np.linalg.norm(out, axis=1, keepdims=True)


@pytest.fixture(scope="session")
def seeded_shop(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("seed", ROOT / "data" / "seed.py")
    seed = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seed)
    seed.DB = tmp_path_factory.mktemp("shop") / "shop.db"
    seed.main()
    return seed.DB


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch, seeded_shop):
    """Every test gets its own copies, so tests never touch your real data or each other."""
    monkeypatch.setattr(settings, "shop_db", shutil.copy(seeded_shop, tmp_path / "shop.db"))
    monkeypatch.setattr(settings, "copilot_db", tmp_path / "copilot.db")
    monkeypatch.setattr(store, "embed", fake_embed)
    monkeypatch.setattr(retrieval, "embed", fake_embed)


@pytest.fixture
def index():
    for file in (ROOT / "data" / "docs").glob("*.md"):
        store.upsert(file.stem, file.read_text(encoding="utf-8"))


class FakeCall:
    """Looks like a tool call of the OpenAI client."""

    def __init__(self, name: str, arguments: str, id: str = "call_1"):
        self.id, self.function = id, SimpleNamespace(name=name, arguments=arguments)

    def model_dump(self) -> dict:
        return {"id": self.id, "type": "function", "function": vars(self.function)}


@pytest.fixture
def fake_chat(monkeypatch):
    """fake_chat([("get_order", '{"order_id": 1001}'), "The answer"]) plays these replies one by one."""
    def install(script: list):
        replies = iter(script)

        def chat(messages, **options):
            reply = next(replies)
            message = (SimpleNamespace(content=reply, tool_calls=None) if isinstance(reply, str)
                       else SimpleNamespace(content="", tool_calls=[FakeCall(*reply)]))
            return SimpleNamespace(choices=[SimpleNamespace(message=message)])
        monkeypatch.setattr("app.agent.chat", chat)
    return install
