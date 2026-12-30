"""Metrics in plain Python."""


def recall_at_k(retrieved: list[str], relevant: list[str], k: int) -> float:
    """Which part of the relevant chunks is in the first k results?"""
    if not relevant:
        raise ValueError("recall is not defined without relevant items")
    return len(set(retrieved[:k]) & set(relevant)) / len(relevant)


def reciprocal_rank(retrieved: list[str], relevant: list[str]) -> float:
    """1 if the first result is relevant, 1/2 for the second place, 0 if it is missing. MRR = the average."""
    return next((1 / rank for rank, item in enumerate(retrieved, 1) if item in relevant), 0.0)


def cohen_kappa(a: list[bool], b: list[bool]) -> float:
    """Agreement between two judges, corrected for luck. 1 = perfect, 0 = no better than chance."""
    observed = sum(x == y for x, y in zip(a, b)) / len(a)
    pa, pb = sum(a) / len(a), sum(b) / len(b)
    chance = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if chance == 1 else (observed - chance) / (1 - chance)


def percentile(values: list[float], p: float) -> float:
    ordered = sorted(values)
    return ordered[min(int(len(ordered) * p), len(ordered) - 1)]
