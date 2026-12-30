import pytest

from app import store
from app.chunking import split_with_overlap
from app.config import ROOT
from app.retrieval import bm25_rank, rrf, search
from evals.metrics import cohen_kappa, recall_at_k, reciprocal_rank


def test_overlap_keeps_every_word_and_has_no_useless_tail():
    parts = split_with_overlap([str(i) for i in range(10)], size=4, overlap=1)
    assert parts == [["0", "1", "2", "3"], ["3", "4", "5", "6"], ["6", "7", "8", "9"]]


def test_overlap_as_large_as_size_would_loop_forever():
    with pytest.raises(ValueError):
        split_with_overlap(["a"], size=4, overlap=4)


def test_bm25_finds_the_exact_code():
    assert bm25_rank("E-503", ["error E-502 brush", "error E-503 battery"]) == [1]


def test_rrf_rewards_items_that_are_high_in_both_lists():
    assert rrf([[1, 2, 3], [3, 1, 4]])[0] == 1


def test_support_can_never_find_hr_or_finance_documents(index):
    for question in ("salary band support agent", "chargeback deadline"):
        assert {h.chunk.group for h in search(question, {"staff"}, k=50)} == {"staff"}
    assert search("salary band support agent", {"staff", "hr"})[0].chunk.doc_id == "salary-bands"


def test_changed_document_replaces_old_chunks_and_archived_disappears():
    raw = (ROOT / "data" / "docs" / "shipping.md").read_text(encoding="utf-8")
    assert store.upsert("shipping", raw).startswith("indexed")
    assert store.upsert("shipping", raw) == "unchanged"
    store.upsert("shipping", raw.replace("9.95", "11.95"))
    texts = " ".join(c.text for c in store.load({"staff"})[0])
    assert "11.95" in texts and "9.95" not in texts
    assert store.upsert("shipping", raw.replace("status: current", "status: archived")) == "archived, removed"
    assert store.load({"staff"})[0] == []


def test_metrics():
    assert recall_at_k(["a", "b", "c"], ["b", "x"], 2) == 0.5
    assert reciprocal_rank(["a", "b"], ["b"]) == 0.5
    assert cohen_kappa([True, False], [True, False]) == 1
