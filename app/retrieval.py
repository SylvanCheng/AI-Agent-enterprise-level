"""Hybrid search: permission filter -> keywords + vectors -> RRF -> optional reranker."""
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache

import numpy as np

from app import store
from app.chunking import Chunk
from app.embeddings import embed


@dataclass
class Hit:
    chunk: Chunk
    score: float       # score of the last stage; only good for sorting
    similarity: float  # cosine similarity; used to decide "we have no answer"


def tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z]+-\d+|\w+", text.lower())  # keeps an error code like e-503 in one piece


def bm25_rank(query: str, texts: list[str], k1: float = 1.5, b: float = 0.75) -> list[int]:
    """Classic keyword ranking: rare words count more, repeated words count less and less."""
    docs = [Counter(tokenize(t)) for t in texts]
    lengths = [sum(d.values()) for d in docs]
    average = sum(lengths) / len(lengths)
    scores = [0.0] * len(docs)
    for word in set(tokenize(query)):
        containing = sum(word in d for d in docs)
        idf = math.log(1 + (len(docs) - containing + 0.5) / (containing + 0.5))
        for i, d in enumerate(docs):
            tf = d[word]
            scores[i] += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * lengths[i] / average))
    return [i for i in np.argsort(scores)[::-1].tolist() if scores[i] > 0]


def rrf(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Merge rankings by position, because BM25 scores and cosine scores cannot be compared."""
    scores: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] += 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)


@lru_cache(maxsize=1000)
def query_vector(question: str) -> np.ndarray:
    """The same question gives the same vector, so we compute it once. The evals ask every question five times."""
    return embed([question], is_query=True)[0]


@lru_cache
def _cross_encoder():
    from fastembed.rerank.cross_encoder import TextCrossEncoder  # downloads about 90 MB on first use
    return TextCrossEncoder(model_name="Xenova/ms-marco-MiniLM-L-6-v2")


def search(question: str, groups: set[str], k: int = 4, mode: str = "hybrid", candidates: int = 12) -> list[Hit]:
    """mode: dense | bm25 | hybrid | rerank"""
    chunks, vectors = store.load(groups)
    if not chunks:
        return []
    texts = [c.text for c in chunks]
    similarity = vectors @ query_vector(question)
    dense = np.argsort(-similarity).tolist()
    if mode == "dense":
        order = dense
    elif mode == "bm25":
        order = bm25_rank(question, texts)
    else:
        order = rrf([dense[:candidates], bm25_rank(question, texts)[:candidates]])
    if mode == "rerank":  # slow but precise: read question and chunk together
        order = order[:candidates]
        scores = list(_cross_encoder().rerank(question, [texts[i] for i in order]))
        order = [i for _, i in sorted(zip(scores, order), reverse=True)]
    return [Hit(chunks[i], 1 / (rank + 1), float(similarity[i])) for rank, i in enumerate(order[:k])]
