# Architecture & Simulation

Brief overview of how the platform is structured and how ticks and fills are simulated.

---

## Overall architecture

- **Event bus (in-memory)** — Services and simulators publish/subscribe to events. In production this would be a message queue (e.g. Kafka or an internal bus).
- **Write path** — `POST /trades` → **TradeBookingService** persists the trade, publishes **TradeCreated**. **FillSimulator** (subscribes to TradeCreated) produces fills and publishes **ExecutionCreated**. **TradeBookingService** (subscribes to ExecutionCreated) updates trade status (PENDING → PARTIALLY_FILLED / FILLED) and persists.
- **Read path** — **BlotterService** and **PositionPnlService** are **query-based**: they read from the database (trades + executions) and do not maintain in-memory state from events. That keeps state replayable and consistent across restarts.
- **Persistence** — PostgreSQL: `trades` (booked orders), `executions` (fills). Migrations in `src/trading_platform/db/migrations/`.

---

## Tick simulation

**TickSimulator** generates synthetic market prices and publishes **TickEvent** on the event bus.

- **Model:** Random walk per symbol (price change each tick).
- **Config:** `tick_interval` (seconds between ticks), `volatility` (e.g. 0.02 = 2%), `symbols`, optional `initial_prices`.
- **Use:** Feeds **FillSimulator** (fill price near market) and **PositionPnlService** (latest price for unrealized P&L). Keeps a per-symbol current price that others can read.
- **Started:** With the API server in `main.py` startup; runs in a background task.

---

## Fill simulation

**FillSimulator** turns **TradeCreated** events into **ExecutionCreated** (and persists executions to the DB).

- **Flow:** Subscribes to **TradeCreated**. For each trade, waits a random delay (`fill_delay_min`–`fill_delay_max`), then generates one or more fills. Fill price is derived from the latest **TickEvent** for that symbol ± a spread (`fill_spread_bps`). Can do full fill or partial fill with probability `partial_fill_probability`. Each fill is written to the `executions` table and **ExecutionCreated** is published.
- **Config:** `fill_delay_min`, `fill_delay_max`, `partial_fill_probability`, `fill_spread_bps`.
- **Trade status:** Not updated by the simulator. **TradeBookingService** subscribes to **ExecutionCreated** and updates `trades.status` (and any other trade fields) from the executions in the DB.
- **Started:** With the API server in `main.py` startup.

---

## Trade simulator (optional)

**TradeSimulator** periodically calls **TradeBookingService.create_trade(...)** with random book, symbol, side, quantity, etc. It is only for generating continuous flow in development/demos; no event subscription, just scheduled writes. Can be disabled or adjusted in `main.py`.

---

## Summary

| Component           | Role |
|--------------------|------|
| Event bus           | Decouples trade booking, fill sim, and trade-status updates. |
| TickSimulator       | Publishes TickEvent; provides synthetic market prices. |
| FillSimulator       | Subscribes to TradeCreated; produces ExecutionCreated and persists executions. |
| TradeBookingService | Writes trades, subscribes to ExecutionCreated, updates trade status from DB. |
| BlotterService      | Read-only; queries trades + executions for blotter view. |
| PositionPnlService  | Read-only; queries executions for positions; uses TickSimulator for last price → unrealized P&L. |
