# Trading Platform

Event-driven domestic equities trading platform: trade booking, blotter, positions, and P&L. Exposes a REST API and an MCP server for agentic workflows.

## Requirements

- Python 3.11+
- [uv](https://docs.astral.sh/uv/) (recommended) or pip
- PostgreSQL (for persistence)

## Setup

```bash
# Install uv (if needed)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Install dependencies
uv sync

# Copy .env.example to .env and set DB_* if required (defaults: localhost, trading_platform DB)
```

## Run

**REST API** (port 8000):

```bash
uv run uvicorn trading_platform.main:app --reload
```

- **Health:** `GET http://localhost:8000/health`
- **Trades:** `POST/GET/PUT/DELETE http://localhost:8000/trades`
- **Blotter:** `GET http://localhost:8000/blotter?book_id=BOOK1`
- **Executions:** `GET http://localhost:8000/blotter/executions`
- **Positions:** `GET http://localhost:8000/positions`, `GET http://localhost:8000/positions/pnl`

**MCP server** (port 8001, for agentic/planner integration):

```bash
uv run python -m trading_platform.mcp_server
```

Tools: `getBlotter`, `getExecutions`, `getPositions`, `getPnl`. Connect at `http://localhost:8001/mcp` (set `TRADING_MCP_URL` in the agentic repo). See [docs/MCP.md](docs/MCP.md) for session flow and curl examples.

## Project layout

- `src/trading_platform/` — API, services (trade booking, blotter, position/P&L), simulators (tick, fill, trade), MCP server
- `src/trading_platform/db/` — connection pool, migrations
- `docs/` — MCP, production hardening, DB notes

## Docs

- [Architecture & simulation](docs/architecture.md) — Event bus, tick/fill simulation, read vs write path
- [MCP server](docs/MCP.md) — Run, connect, tools/list, tools/call, curl
- [Production hardening](docs/production-hardening.md) — Checklist by service
