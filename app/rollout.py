"""Canary release: a small, fixed part of the users gets the new version."""
import hashlib


def in_canary(user: str, percent: int, experiment: str) -> bool:
    """The same user always gets the same answer, and every experiment mixes the users differently."""
    bucket = int(hashlib.sha256(f"{experiment}:{user}".encode()).hexdigest(), 16) % 100
    return bucket < percent
