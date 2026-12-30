"""Who is asking? The user object comes from the login, never from the model or the chat text."""
from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    name: str
    role: str                 # support | manager | hr
    groups: frozenset[str]    # which documents this person may read


USERS = {u.name: u for u in (
    User("anna", "support", frozenset({"staff"})),
    User("bram", "manager", frozenset({"staff", "finance"})),
    User("chloe", "hr", frozenset({"staff", "hr"})),
)}
