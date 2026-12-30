"""An MCP client: it finds the tools by itself, it does not import our code. Run: uv run -m examples.mcp_client"""
import asyncio
import sys

from mcp import Client, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main() -> None:
    server = StdioServerParameters(command=sys.executable, args=["-m", "app.mcp_server"])
    async with Client(stdio_client(server)) as client:
        for tool in (await client.list_tools()).tools:
            print("tool    :", tool.name, "-", tool.description)
        print("result  :", (await client.call_tool("get_order", {"order_id": 1004})).content[0].text)
        print("resource:", (await client.read_resource("shop://refund-rules")).contents[0].text)


asyncio.run(main())
