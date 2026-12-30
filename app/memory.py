"""Keep a long chat inside the context window: old turns become a summary, recent turns stay word for word."""
from app.llm import ask


def compact(history: list[dict], keep_last: int = 4) -> list[dict]:
    if len(history) <= keep_last + 2:  # still short: do not pay for a summary
        return history
    old, recent = history[:-keep_last], history[-keep_last:]
    text = "\n".join(f"{m['role']}: {m['content']}" for m in old)
    summary = ask("Summarise this chat in at most 60 words. Keep every order number, amount and decision "
                  f"exactly as written.\n\n{text}", max_tokens=120)
    return [{"role": "user", "content": f"(Summary of the earlier chat: {summary})"},
            {"role": "assistant", "content": "Understood."}, *recent]
