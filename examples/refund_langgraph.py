"""The refund flow as a LangGraph workflow: it can stop for a human and continue later, even after a restart.
Uses a copy of the shop database. Run: uv run -m examples.refund_langgraph"""
import shutil
import tempfile
from pathlib import Path
from typing import TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app import refunds
from app.config import settings
from app.users import USERS

settings.shop_db = Path(shutil.copy(settings.shop_db, tempfile.mkdtemp()))


class State(TypedDict, total=False):
    order_id: int
    reason: str
    refund: dict
    message: str


def request(state: State) -> State:
    return {"refund": refunds.request_refund(state["order_id"], state["reason"], USERS["anna"])}


def needs_human(state: State) -> str:
    return "approval" if state["refund"]["status"] == "pending" else "notify"


def approval(state: State) -> State:
    approved = interrupt({"question": "Approve this refund?", **state["refund"]})   # the graph stops here
    return {"refund": refunds.decide(state["refund"]["refund_id"], approved, USERS["bram"])}


def notify(state: State) -> State:
    return {"message": f"Order {state['order_id']}: refund is {state['refund']['status']}."}


graph = StateGraph(State)
graph.add_node("request", request)
graph.add_node("approval", approval)
graph.add_node("notify", notify)
graph.add_edge(START, "request")
graph.add_conditional_edges("request", needs_human, ["approval", "notify"])
graph.add_edge("approval", "notify")
graph.add_edge("notify", END)
app = graph.compile(checkpointer=InMemorySaver())     # production: a PostgreSQL checkpointer

print("small :", app.invoke({"order_id": 1001, "reason": "bad sound"}, {"configurable": {"thread_id": "case-1"}})["message"])

config = {"configurable": {"thread_id": "case-2"}}
paused = app.invoke({"order_id": 1002, "reason": "changed mind"}, config)
print("large : paused at", app.get_state(config).next, "->", paused["__interrupt__"][0].value)
print("        ... the manager answers hours later ...")
print("large :", app.invoke(Command(resume=True), config)["message"])
print("\nThe graph:\n" + app.get_graph().draw_mermaid())
