"""Blotter API endpoints"""

import asyncio
import json
from typing import List, Optional

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect

from ..models.execution import Execution
from ..services.blotter import BlotterService


def create_blotter_router(blotter_service: BlotterService) -> APIRouter:
    """
    Create blotter router with service dependency.

    Args:
        blotter_service: Blotter service instance

    Returns:
        Configured FastAPI router
    """
    router = APIRouter(prefix="/blotter", tags=["blotter"])

    @router.get("", response_model=List[dict])
    async def get_blotter(book_id: Optional[str] = None):
        """
        Get blotter view (trades with aggregated execution data).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of blotter entries with:
            - trade_id, book_id, symbol, side, qty, limit_price
            - filled_qty, avg_fill_price, status
        """
        try:
            return await blotter_service.get_blotter(book_id=book_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error getting blotter: {str(e)}")

    @router.get("/executions", response_model=List[Execution])
    async def get_executions(book_id: Optional[str] = None):
        """
        Get executions list (raw fills).

        Args:
            book_id: Optional book ID to filter by

        Returns:
            List of executions
        """
        try:
            return await blotter_service.get_executions(book_id=book_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Error getting executions: {str(e)}")

    @router.websocket("/stream")
    async def stream_blotter(websocket: WebSocket, book_id: Optional[str] = None):
        """
        WebSocket endpoint to stream blotter updates in real-time.
        
        Connects and sends blotter data every second.
        Client can filter by book_id via query parameter.
        
        Example:
            ws://localhost:8000/blotter/stream?book_id=BOOK1
        """
        await websocket.accept()
        
        try:
            while True:
                # Get current blotter state
                blotter_data = await blotter_service.get_blotter(book_id=book_id)
                
                # Send to client as JSON
                await websocket.send_json(blotter_data)
                
                # Wait 1 second before next update
                await asyncio.sleep(1.0)
                
        except WebSocketDisconnect:
            # Client disconnected, exit gracefully
            pass
        except Exception as e:
            # Send error and close
            await websocket.send_json({"error": str(e)})
            await websocket.close()

    return router

