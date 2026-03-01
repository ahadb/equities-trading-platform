"""
MCP server for the trading platform.

Exposes tools (getBlotter, getExecutions, getPositions, getPnl) so the agentic repo
can discover and call them via MCP tools/list and tools/call. One source of truth:
this repo defines the tool schemas; the agentic repo only consumes.

Run:
  uv run python -m trading_platform.mcp_server

Connect (agentic repo):
  TRADING_MCP_URL=http://localhost:8001/mcp  # or set MCP_PORT=8001
"""

import os
from typing import Annotated, List, Optional

from pydantic import Field
from mcp.server.fastmcp import FastMCP

# Bootstrap DB and services so tools can run (same code path as API)
from trading_platform.db.connection import init_connection_pool
from trading_platform.services.blotter import BlotterService
from trading_platform.services.position_pnl import PositionPnlService

# Initialize DB pool once (required for BlotterService / PositionPnlService)
init_connection_pool()

# Services (no event_bus needed for query-only; PositionPnlService without tick_simulator
# returns positions with unrealized_pnl=0 when no live prices)
_blotter = BlotterService(event_bus=None)
_position_pnl = PositionPnlService(event_bus=None, tick_simulator=None)

# MCP server: streamable-http on configurable port (default 8001 to avoid clashing with API on 8000)
_port = int(os.environ.get("MCP_PORT", "8001"))
_host = os.environ.get("MCP_HOST", "127.0.0.1")

mcp = FastMCP(
    "Trading Platform",
    json_response=True,
)

# Override port/host so agentic can connect to a dedicated MCP endpoint
mcp.settings.port = _port
mcp.settings.host = _host


@mcp.tool()
async def getBlotter(
    book_id: Annotated[
        Optional[str],
        Field(description="Book ID to filter by (e.g. BOOK1, BOOK2). Omit for all books."),
    ] = None,
    limit: Annotated[
        Optional[int],
        Field(description="Maximum number of blotter entries to return. Omit for no limit."),
    ] = None,
) -> List[dict]:
    """Get blotter view: trades with aggregated execution data (filled_qty, avg_fill_price, status)."""
    rows = await _blotter.get_blotter(book_id=book_id)
    
    print({
        "rows": rows,
        "bookId": book_id
    })

    if limit is not None and limit > 0:
        rows = rows[:limit]
    return rows


@mcp.tool()
async def getExecutions(
    book_id: Annotated[
        Optional[str],
        Field(description="Book ID to filter by (e.g. BOOK1, BOOK2). Omit for all books."),
    ] = None,
    limit: Annotated[
        Optional[int],
        Field(description="Maximum number of executions to return. Omit for no limit."),
    ] = None,
) -> List[dict]:
    """Get list of executions (raw fills)."""
    executions = await _blotter.get_executions(book_id=book_id)
    result = [e.model_dump(mode="json") for e in executions]
    if limit is not None and limit > 0:
        result = result[:limit]
    return result


@mcp.tool()
async def getPositions(
    book_id: Annotated[
        Optional[str],
        Field(description="Book ID to filter by (e.g. BOOK1, BOOK2). Omit for all books."),
    ] = None,
    limit: Annotated[
        Optional[int],
        Field(description="Maximum number of position rows to return. Omit for no limit."),
    ] = None,
) -> List[dict]:
    """Get positions per (book_id, symbol): position_qty, avg_cost, last_price, realized_pnl, unrealized_pnl. Unrealized P&L may be 0 without a live tick feed."""
    rows = await _position_pnl.get_positions(book_id=book_id)
    if limit is not None and limit > 0:
        rows = rows[:limit]
    return rows


@mcp.tool()
async def getPnl(
    book_id: Annotated[
        Optional[str],
        Field(description="Book ID to filter by (e.g. BOOK1, BOOK2). Omit for all books."),
    ] = None,
    positions_limit: Annotated[
        Optional[int],
        Field(description="Maximum number of positions to include in the positions list. Omit for no limit."),
    ] = None,
) -> dict:
    """Get P&L summary: total_realized_pnl, total_unrealized_pnl, total_pnl, and list of positions."""
    data = await _position_pnl.get_pnl(book_id=book_id)
    if positions_limit is not None and positions_limit > 0 and "positions" in data:
        data = {**data, "positions": data["positions"][:positions_limit]}
    return data


def main() -> None:
    mcp.run(transport="streamable-http")


if __name__ == "__main__":
    main()
