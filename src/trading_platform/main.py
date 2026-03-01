"""Main entry point for trading platform API server"""

import os
import sys

import uvicorn

from .api import create_app
from .bus.event_bus import InMemoryEventBus
from .logging_config import configure_logging, get_logger
from .simulators.fill_simulator import FillSimulator
from .simulators.tick_simulator import TickSimulator
from .simulators.trade_simulator import TradeSimulator

# Configure structured logging
# Use JSON logs in production (set JSON_LOGS=true), colored console in development
json_logs = os.getenv("JSON_LOGS", "false").lower() == "true"
log_level = os.getenv("LOG_LEVEL", "INFO")
configure_logging(level=log_level, json_logs=json_logs)

logger = get_logger(__name__)

# Create event bus
event_bus = InMemoryEventBus()

# Create FastAPI app (exported for uvicorn and debugging)
app = create_app(event_bus=event_bus)

# Initialize tick simulator (will be started on app startup)
tick_simulator = TickSimulator(
    event_bus=event_bus,
    symbols=["AAPL", "MSFT", "GOOGL", "TSLA", "NVDA"],
    tick_interval=1.0,  # 1 second between ticks
    volatility=0.02,  # 2% volatility
)

# Initialize fill simulator (will be started on app startup)
fill_simulator = FillSimulator(
    event_bus=event_bus,
    fill_delay_min=0.5,  # Minimum 0.5 seconds before fill
    fill_delay_max=3.0,  # Maximum 3 seconds before fill
    partial_fill_probability=0.3,  # 30% chance of partial fill
    fill_spread_bps=5,  # 5 basis points spread from market price
)

# Initialize trade simulator (will be started on app startup)
# This auto-generates trades so we have data flowing for Position/P&L
# Note: trade_service will be set in startup_event after app is created
trade_simulator = None  # Will be initialized in startup_event


@app.on_event("startup")
async def startup_event():
    """Start background services on application startup."""
    # Get trade service from app state (created in create_app)
    trade_service = app.state.trade_service
    
    # Start trade booking service (subscribes to ExecutionCreated events)
    await trade_service.start()
    
    # Start blotter service (subscribes to events)
    # BlotterService is initialized in create_app and stored in app.state
    blotter_service = app.state.blotter_service
    await blotter_service.start()
    
    # Start position/P&L service (query-based, needs tick_simulator for latest prices)
    position_pnl_service = app.state.position_pnl_service
    # Set tick_simulator for getting latest prices
    position_pnl_service.tick_simulator = tick_simulator
    await position_pnl_service.start()
    
    # Initialize and start trade simulator
    # This auto-generates trades so we have data flowing for Position/P&L
    global trade_simulator
    trade_simulator = TradeSimulator(
        trade_service=trade_service,
        book_ids=["BOOK1", "BOOK2"],  # Multiple books for testing
        symbols=["AAPL", "MSFT", "GOOGL", "TSLA", "NVDA"],
        trade_interval=2.5,  # Create a trade every 2.5 seconds
        min_qty=10,
        max_qty=500,
    )
    
    # Start simulators
    await tick_simulator.start()
    await fill_simulator.start()
    await trade_simulator.start()
    logger.info("Application startup complete")


@app.on_event("shutdown")
async def shutdown_event():
    """Stop background services on application shutdown."""
    # Stop trade booking service
    trade_service = app.state.trade_service
    await trade_service.stop()
    
    # Stop blotter service
    blotter_service = app.state.blotter_service
    await blotter_service.stop()
    
    # Stop position/P&L service
    position_pnl_service = app.state.position_pnl_service
    await position_pnl_service.stop()
    
    await tick_simulator.stop()
    await fill_simulator.stop()
    if trade_simulator:
        await trade_simulator.stop()
    logger.info("Application shutdown complete")

if __name__ == "__main__":
    # Run server
    uvicorn.run(app, host="0.0.0.0", port=8000)

