"""The agent with safety layers. The model proposes, the code decides."""
import json
import time
from collections.abc import Iterator

from app.guards import looks_like_injection, redact, restore, unsupported_numbers
from app.llm import chat
from app.prompts import load_prompt
from app.tools import TOOLS, execute, tools_for
from app.trace import span
from app.users import User

MAX_STEPS = 6
MAX_SECONDS = 120
MAX_RESULT_CHARS = 3000
STOPPED = "I could not finish this safely, so I stopped. Please hand this case to a colleague."


def run_agent(question: str, user: User, history: list[dict] | None = None, *, guarded: bool = True) -> Iterator[dict]:
    """Events: {"type": "tool", ...} for every step, then exactly one {"type": "answer", ...}"""
    private: dict[str, str] = {}                       # layer 1: personal data does not reach the model
    chat_so_far = [*(history or []), {"role": "user", "content": question}]
    messages = [{"role": "system", "content": load_prompt("agent_v1")},
                *({**m, "content": redact(m["content"], private)} for m in chat_so_far)]
    seen: set[tuple[str, str]] = set()
    sources: list[str] = []                             # collected by code: the model may forget to cite
    evidence = json.dumps(messages, ensure_ascii=False)
    suspicious = guarded and looks_like_injection(question)
    deadline = time.monotonic() + MAX_SECONDS
    for _ in range(MAX_STEPS):
        if time.monotonic() > deadline:
            break
        reply = chat(messages, tools=tools_for(user)).choices[0].message
        if not reply.tool_calls:
            text = reply.content or STOPPED
            if guarded and (wrong := unsupported_numbers(text, evidence)):   # layer 4: check before showing
                text += f"\n\n(Please check: I have no source for {', '.join(sorted(wrong))}.)"
            yield {"type": "answer", "text": restore(text, private), "sources": sources}
            return
        messages.append({"role": "assistant", "content": reply.content or "",
                         "tool_calls": [c.model_dump() for c in reply.tool_calls]})
        for call in reply.tool_calls:
            name, args = call.function.name, call.function.arguments
            with span(f"tool:{name}", args=args) as s:
                if (name, args) in seen:
                    result = {"error": "you already made this exact call; use the earlier result"}
                elif suspicious and name in TOOLS and TOOLS[name].writes:    # layer 3: after bad text, no writes
                    result = {"error": "blocked: suspicious text was read in this conversation, a human must do this"}
                else:
                    seen.add((name, args))
                    result = execute(name, args, user)
                    sources += result.get("sources", [])
                text = json.dumps(result, ensure_ascii=False, default=str)[:MAX_RESULT_CHARS]
                if guarded and looks_like_injection(text):                   # layer 2: scan everything we read
                    suspicious = True
                s["suspicious"], s["error_result"] = suspicious, result.get("error")
            evidence += text
            messages.append({"role": "tool", "tool_call_id": call.id, "content": text})
            yield {"type": "tool", "name": name, "args": args, "result": text}
    yield {"type": "answer", "text": STOPPED, "sources": sources}
