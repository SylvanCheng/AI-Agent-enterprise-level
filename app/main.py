"""HTTP layer: check who you are, validate the input, call the services, send the result. No business rules here."""
import asyncio
import json
import time
from collections import defaultdict, deque
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field

from app import chats, refunds, trace
from app.agent import run_agent
from app.auth import CurrentUser, create_token
from app.memory import compact

app = FastAPI(title="Polder Copilot")
recent: dict[str, deque] = defaultdict(deque)  # with more than one server this belongs in Redis


def check_rate(user: str, limit: int = 20, window: float = 60) -> None:
    """At most 20 questions per user per minute. Protects the budget and the other users."""
    now, times = time.monotonic(), recent[user]
    while times and now - times[0] > window:
        times.popleft()
    if len(times) >= limit:
        raise HTTPException(429, "too many questions, please wait a minute", headers={"Retry-After": "60"})
    times.append(now)


class Login(BaseModel):
    name: str
    password: str


class Message(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class Feedback(BaseModel):
    value: Literal[1, -1]


class Decision(BaseModel):
    approve: bool


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/login")
def login(body: Login):
    return {"token": create_token(body.name, body.password)}


@app.post("/conversations", status_code=201)
def new_conversation(user: CurrentUser):
    return {"id": chats.create(user.name)}


@app.get("/conversations/{cid}/messages")
def read_messages(cid: str, user: CurrentUser):
    if not chats.belongs_to(cid, user.name):
        raise HTTPException(404, "conversation not found")  # 404 and not 403: do not confirm that it exists
    return chats.history(cid)


@app.post("/conversations/{cid}/messages")
async def send_message(cid: str, body: Message, user: CurrentUser, request: Request):
    if not chats.belongs_to(cid, user.name):
        raise HTTPException(404, "conversation not found")

    check_rate(user.name)
    record = trace.Trace(user.name, body.text)

    async def events():
        trace.current.set(record)  # to_thread copies this into the worker thread
        try:
            past = [{"role": m["role"], "content": m["content"]} for m in chats.history(cid)]
            past = await asyncio.to_thread(compact, past)
            chats.add(cid, "user", body.text)
            steps = run_agent(body.text, user, past)
            # The agent blocks while the model thinks. to_thread keeps the event loop free for other users.
            while (event := await asyncio.to_thread(next, steps, None)) is not None:
                if await request.is_disconnected():  # the user closed the page: stop paying for tokens
                    return
                if event["type"] == "answer":
                    event["message_id"] = chats.add(cid, "assistant", event["text"])
                    trace.save(record, event["text"], "ok", event["message_id"])
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as error:  # the HTTP status is already sent, so an error must travel as an event
            trace.save(record, repr(error), "error")
            yield f"data: {json.dumps({'type': 'error', 'text': 'Something went wrong. Please try again.'})}\n\n"

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.post("/messages/{mid}/feedback", status_code=204)
def feedback(mid: str, body: Feedback, user: CurrentUser):
    if not chats.set_feedback(mid, user.name, body.value):
        raise HTTPException(404, "message not found")


@app.get("/approvals")
def approvals(user: CurrentUser):
    if user.role != "manager":
        raise HTTPException(403, "only managers can see approvals")
    return refunds.pending()


@app.post("/approvals/{refund_id}")
def decide(refund_id: int, body: Decision, user: CurrentUser):
    try:
        return refunds.decide(refund_id, body.approve, user)
    except refunds.RefundError as error:
        raise HTTPException(409 if user.role == "manager" else 403, str(error)) from error
