# MCP server (trading repo)

## Goal

The **trading repo** exposes tools via an MCP server. The **agentic repo** calls that server to discover tools (`tools/list`) and invoke them (`tools/call`). **One source of truth:** the trading repo defines tool names, descriptions, and parameters; the agentic repo only consumes.

---

## Quick: start server and send messages

**Terminal 1 – start the MCP server:**
```bash
uv run python -m trading_platform.mcp_server
```
(Listens on `http://127.0.0.1:8001/mcp`.)

**Terminal 2 – send MCP messages (tools/list, tools/call):**

The MCP protocol uses JSON-RPC 2.0 over Streamable HTTP. Easiest is to use the Python MCP client so the SDK handles the framing and messages:

```bash
uv run python scripts/mcp_client_demo.py
```

That script connects to the server, calls `tools/list` (lists getBlotter, getExecutions, getPositions, getPnl), then calls `getBlotter()` and prints the result. To point at another URL: `TRADING_MCP_URL=http://host:port/mcp uv run python scripts/mcp_client_demo.py`.

---

## Calling the MCP server via raw HTTP (curl)

MCP over Streamable HTTP is **not** “one REST URL per action.” It’s a **session-based protocol**: you POST JSON-RPC messages to the **same endpoint** (`http://localhost:8001/mcp`), and you must do a short handshake first.

**Flow:**

1. **Initialize** – POST one JSON-RPC `initialize` request. The server responds with a result and sends a session ID in the **response header** `Mcp-Session-Id`.
2. **Initialized** – POST a `notifications/initialized` notification (no `id`), including the session ID in the request header. Server typically returns `202 Accepted`.
3. **Tools/list or tools/call** – POST JSON-RPC `tools/list` or `tools/call` requests, again to the same URL, with the session ID and protocol version in the **request headers**.

**Required headers on every POST:**

- `Accept: application/json, text/event-stream`
- `Content-Type: application/json`
- After step 1, on all later requests: `Mcp-Session-Id: <value from step 1>` and `MCP-Protocol-Version: 2024-11-05` (or the version the server returned in `initialize`).

**Get full response (headers + body) and grab session ID**

- **All output to terminal (headers then body):**  
  Use `-i` so curl prints response headers followed by the body:
  ```bash
  curl -i -X POST http://localhost:8001/mcp \
    -H "Accept: application/json, text/event-stream" \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'
  ```
  Look for the header line: `Mcp-Session-Id: <value>` (or `mcp-session-id:` depending on server).

- **Pretty-print the JSON response body:**  
  Save headers and body, then format the body with `jq` (install with `brew install jq` if needed):
  ```bash
  curl -s -D headers.txt -o body.json -X POST http://localhost:8001/mcp \
    -H "Accept: application/json, text/event-stream" \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'

  echo "--- Headers ---" && cat headers.txt
  echo "--- Body (pretty) ---" && jq . body.json
  ```
  If the server returns SSE (stream), the body may not be one JSON object; then `jq . body.json` can fail—use the `-i` variant above to inspect raw output.

- **Save headers and body separately, then extract session ID:**
  ```bash
  curl -s -D headers.txt -o body.json -X POST http://localhost:8001/mcp \
    -H "Accept: application/json, text/event-stream" \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'

  # Session ID from headers (case-insensitive)
  grep -i 'mcp-session-id' headers.txt
  # Or capture value only (e.g. for use in next request):
  export SESSION_ID=$(grep -i 'mcp-session-id' headers.txt | sed 's/.*: *//' | tr -d '\r')
  echo "Session ID: $SESSION_ID"
  ```
  Use `body.json` for the full JSON-RPC response body.

- **One-liner to print only the session ID:**
  ```bash
  curl -s -D - -o /dev/null -X POST http://localhost:8001/mcp \
    -H "Accept: application/json, text/event-stream" \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}' \
  | grep -i 'mcp-session-id' | sed 's/.*: *//' | tr -d '\r'
  ```

**Example (replace `YOUR_SESSION_ID_HERE` with the value from step 1, or use `$SESSION_ID` if you exported it):**

```bash
# 1) Initialize – get full response and extract Mcp-Session-Id (see above)
curl -s -D - -X POST http://localhost:8001/mcp \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"curl","version":"1.0"}}}'
# Session ID is in the response headers (Mcp-Session-Id). Body is the JSON-RPC result.

# 2) Send initialized (use the session ID from step 1)
curl -s -X POST http://localhost:8001/mcp \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -H "Mcp-Session-Id: YOUR_SESSION_ID_HERE" \
  -H "MCP-Protocol-Version: 2024-11-05" \
  -d '{"jsonrpc":"2.0","method":"notifications/initialized"}'

# 3) List tools
curl -s -X POST http://localhost:8001/mcp \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -H "Mcp-Session-Id: YOUR_SESSION_ID_HERE" \
  -H "MCP-Protocol-Version: 2024-11-05" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'

# 4) Call getBlotter
curl -s -X POST http://localhost:8001/mcp \
  -H "Accept: application/json, text/event-stream" \
  -H "Content-Type: application/json" \
  -H "Mcp-Session-Id: YOUR_SESSION_ID_HERE" \
  -H "MCP-Protocol-Version: 2024-11-05" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"getBlotter","arguments":{}}}'
```

The server may respond with a single JSON body or with an SSE stream (`Content-Type: text/event-stream`); in the latter case the JSON-RPC response is inside the stream. For a quick test, the Python script above is simpler because the MCP client handles the session and any streaming for you.

---

## Running the MCP server

From the trading repo root:

```bash
uv run python -m trading_platform.mcp_server
```

Or with the MCP CLI (if you use `uv run mcp run`):

```bash
uv run mcp run src/trading_platform/mcp_server.py:mcp --transport streamable-http
```

**Environment (optional):**

| Variable    | Default     | Description                    |
|------------|-------------|--------------------------------|
| `MCP_PORT` | `8001`      | Port for the MCP HTTP server.  |
| `MCP_HOST` | `127.0.0.1` | Host to bind (use `0.0.0.0` for all interfaces). |

The API server runs on port **8000** by default; the MCP server uses **8001** so both can run at once.

**Transport:** Streamable HTTP. The MCP endpoint path is `/mcp`.

---

## Connecting from the agentic repo

Set the base URL of the trading MCP server (no path):

| Variable           | Example                      | Description                          |
|--------------------|------------------------------|--------------------------------------|
| `TRADING_MCP_URL`  | `http://localhost:8001/mcp`  | Full URL to the MCP endpoint.        |

So:

- **List tools:** MCP request `tools/list` → returns tools with **name**, **description**, and **parameters** (JSON Schema). The agentic repo uses this to pass tools to the planner.
- **Call a tool:** MCP request `tools/call` with tool name and arguments.

No need to duplicate tool schemas in the agentic repo; they come from the trading MCP server.

---

## Tools exposed (source of truth)

| Tool           | Description | Parameters (JSON Schema) |
|----------------|-------------|--------------------------|
| **getBlotter** | Get blotter view: trades with aggregated execution data (filled_qty, avg_fill_price, status). | `book_id` (optional string): filter by book. |
| **getExecutions** | Get list of executions (raw fills). | `book_id` (optional string): filter by book. |
| **getPositions** | Get positions per (book_id, symbol): position_qty, avg_cost, last_price, realized_pnl, unrealized_pnl. | `book_id` (optional string): filter by book. Unrealized P&L may be 0 without a live tick feed. |
| **getPnl** | Get P&L summary: total_realized_pnl, total_unrealized_pnl, total_pnl, and list of positions. | `book_id` (optional string): filter by book. |

Exact **name**, **description**, and **parameters** (including JSON Schema) are defined in this repo and are what the MCP server returns on `tools/list`.

---

## Database

The MCP server uses the same database as the trading API (via `DB_*` env vars / `.env`). Ensure the DB is up and migrations are applied so blotter and position/P&L queries work.
