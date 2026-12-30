"""Prompts are files with a version, so Git shows every change and logs can name the version used."""
from app.config import ROOT


def load_prompt(name: str) -> str:
    """load_prompt("triage_v2") reads prompts/triage_v2.md"""
    return (ROOT / "prompts" / f"{name}.md").read_text(encoding="utf-8").strip()
