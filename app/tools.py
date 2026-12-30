"""The tools of the agent. A tool = name + description + argument schema + function + who may use it."""
import sqlite3
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass

from pydantic import BaseModel, Field, ValidationError

from app import refunds, sql_tool
from app.cache import cached_answer
from app.config import settings
from app.users import User


class SearchDocs(BaseModel):
    question: str = Field(description="A complete question in one sentence")


class GetOrder(BaseModel):
    order_id: int = Field(ge=1000, le=9999, description="The 4 digit order number")


class QuerySales(BaseModel):
    question: str = Field(description="A question about counts, sums, averages or rankings")


class RequestRefund(BaseModel):
    order_id: int = Field(ge=1000, le=9999, description="The 4 digit order number")
    reason: str = Field(min_length=3, description="Why the customer wants the money back")


def search_docs(args: SearchDocs, user: User) -> dict:
    found = cached_answer(args.question, set(user.groups))  # the user's rights, not the agent's rights
    return {"answer": found.text, "sources": found.sources}


def get_order(args: GetOrder, user: User) -> dict:
    with closing(sqlite3.connect(f"file:{settings.shop_db}?mode=ro", uri=True)) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT o.id, p.name AS product, o.quantity, o.amount, o.status, o.created_at, o.delivered_at "
                          "FROM orders o JOIN products p ON p.id = o.product_id WHERE o.id = ?", (args.order_id,)).fetchone()
    return dict(row) if row else {"error": f"order {args.order_id} does not exist; ask the user to check the number"}


def query_sales(args: QuerySales, user: User) -> dict:
    return sql_tool.ask_data(args.question)


def request_refund(args: RequestRefund, user: User) -> dict:
    return refunds.request_refund(args.order_id, args.reason, user)


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    args: type[BaseModel]
    run: Callable[[BaseModel, User], dict]
    roles: frozenset[str] = frozenset({"support", "manager", "hr"})
    writes: bool = False   # write tools change data; they get stricter treatment

    def schema(self) -> dict:
        return {"type": "function", "function": {"name": self.name, "description": self.description,
                                                 "parameters": self.args.model_json_schema()}}


TOOLS = {t.name: t for t in (
    Tool("search_docs", "Find rules in the company documents: returns, shipping, warranty, error codes, approvals. "
         "Use it for 'what is the policy' questions. Not for data about one order.", SearchDocs, search_docs),
    Tool("get_order", "Get product, amount, status and dates of ONE order by its number.", GetOrder, get_order),
    Tool("query_sales", "Calculate over ALL orders: counts, revenue, rankings. Not for one order.",
         QuerySales, query_sales, roles=frozenset({"support", "manager"})),
    Tool("request_refund", "Request a refund for one order. Only when the user clearly asks for a refund. "
         "The system decides if it is paid, waits for approval, or is refused.",
         RequestRefund, request_refund, roles=frozenset({"support", "manager"}), writes=True),
)}


def tools_for(user: User) -> list[dict]:
    """The model does not even see tools that this role may not use."""
    return [t.schema() for t in TOOLS.values() if user.role in t.roles]


def execute(name: str, raw_args: str, user: User) -> dict:
    """Validate, check rights AGAIN, run. Errors go back to the model as text it can act on."""
    tool = TOOLS.get(name)
    if tool is None or user.role not in tool.roles:
        return {"error": f"tool '{name}' is not available"}
    try:
        return tool.run(tool.args.model_validate_json(raw_args), user)
    except ValidationError as error:
        first = error.errors()[0]
        return {"error": f"invalid argument {'.'.join(map(str, first['loc']))}: {first['msg']}"}
    except (refunds.RefundError, sql_tool.SqlRejected) as error:
        return {"error": str(error)}
