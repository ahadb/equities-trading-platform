#!/usr/bin/env python3
"""
Quick demo: send MCP JSON-RPC–style messages to the trading MCP server.

Terminal 1 – start the MCP server:
  uv run python -m trading_platform.mcp_server

Terminal 2 – run this script (uses MCP client, which sends the right JSON-RPC):
  uv run python scripts/mcp_client_demo.py

Uses the official MCP Python client; under the hood it sends initialize, tools/list, tools/call.
"""

import asyncio
import json
import os

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

MCP_URL = os.environ.get("TRADING_MCP_URL", "http://localhost:8001/mcp")


async def main() -> None:
    print(f"Connecting to {MCP_URL} ...")
    async with streamable_http_client(MCP_URL) as (read_stream, write_stream, _):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            # tools/list
            tools_result = await session.list_tools()
            print(f"\nTools ({len(tools_result.tools)}):")
            for t in tools_result.tools:
                print(f"  - {t.name}: {t.description or '(no description)'}")

            # tools/call – getBlotter (no args or book_id)
            print("\nCalling getBlotter() ...")
            result = await session.call_tool("getBlotter", arguments={})
            content = result.content
            if content:
                for c in content:
                    if hasattr(c, "text") and c.text:
                        data = json.loads(c.text)
                        if isinstance(data, list):
                            print(f"  Blotter entries: {len(data)}")
                            if data:
                                print("  First:", json.dumps(data[0], indent=4, default=str))
                        else:
                            print("  Result:", json.dumps(data, indent=2, default=str)[:500])
            else:
                print("  (no content)")

    print("\nDone.")


if __name__ == "__main__":
    asyncio.run(main())
