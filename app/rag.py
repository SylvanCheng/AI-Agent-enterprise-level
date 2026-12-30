"""Online path: condense -> search -> refuse or answer -> check citations.
Run: uv run -m app.rag "What does error E-503 mean?" """
import re
import sys
from dataclasses import dataclass, field

from app.llm import ask, chat
from app.prompts import load_prompt
from app.retrieval import Hit, search

MIN_SIMILARITY = 0.45  # below this we refuse without calling the model; tune it with evals.run_retrieval
NOT_FOUND = "I could not find this in the documents you can access. Please ask your team lead."


@dataclass
class Answer:
    text: str
    refused: bool
    sources: list[str] = field(default_factory=list)  # chunk ids that are really cited
    hits: list[Hit] = field(default_factory=list)


def condense(question: str, history: list[dict]) -> str:
    """'And to Belgium?' -> 'How long does delivery to Belgium take?'"""
    if not history:
        return question
    chat_text = "\n".join(f"{m['role']}: {m['content']}" for m in history[-4:])
    return ask(f"{load_prompt('condense_v1')}\n\nChat:\n{chat_text}\n\nLast question: {question}", max_tokens=80)


def format_sources(hits: list[Hit]) -> str:
    return "\n\n".join(f"<source id=\"{h.chunk.id}\">\n{h.chunk.text}\n</source>" for h in hits)


def cited_ids(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"\[([\w-]+#\d+)\]", text)))


def answer(question: str, groups: set[str], history: list[dict] | None = None, *,
           mode: str = "hybrid", prompt: str = "answer_v2") -> Answer:
    query = condense(question, history or [])
    hits = search(query, groups, mode=mode)
    if not hits or max(h.similarity for h in hits) < MIN_SIMILARITY:
        return Answer(NOT_FOUND, refused=True, hits=hits)
    reply = chat([{"role": "system", "content": load_prompt(prompt)},
                  {"role": "user", "content": f"{format_sources(hits)}\n\nQuestion: {query}"}],
                 max_tokens=250).choices[0].message.content or ""
    if "NOT_FOUND" in reply:
        return Answer(NOT_FOUND, refused=True, hits=hits)
    allowed = {h.chunk.id for h in hits}
    for fake in set(cited_ids(reply)) - allowed:  # the model may invent an id: remove it
        reply = reply.replace(f"[{fake}]", "")
    return Answer(reply.strip(), refused=False, sources=cited_ids(reply), hits=hits)


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What does error E-503 mean?"
    result = answer(q, {"staff"})
    for h in result.hits:
        print(f"{h.similarity:.3f} {h.chunk.id}")
    print("\n" + result.text)
