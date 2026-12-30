"""The same tools for any MCP client (an editor, a desktop assistant, another agent). Read-only on purpose.
Run: uv run -m app.mcp_server      (it waits for a client on stdin; use examples/mcp_client.py to talk to it)"""
import os

from mcp.server import MCPServer

from app import tools
from app.users import USERS

server = MCPServer("polder-shop")
USER = USERS[os.environ.get("COPILOT_USER", "anna")]   # local server: the person who starts it


@server.tool()
def get_order(order_id: int) -> dict:
    """Get product, amount, status and dates of ONE order by its number."""
    return tools.get_order(tools.GetOrder(order_id=order_id), USER)


@server.tool()
def search_docs(question: str) -> dict:
    """Find rules in the company documents: returns, shipping, warranty, error codes, approvals."""
    return tools.search_docs(tools.SearchDocs(question=question), USER)


@server.resource("shop://refund-rules")
def refund_rules() -> str:
    """The refund limits as readable data."""
    return f"Automatic up to {tools.refunds.AUTO_LIMIT:.0f} euros, within {tools.refunds.WINDOW_DAYS} days after delivery."


if __name__ == "__main__":
    server.run("stdio")
