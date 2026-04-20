"""
WebSocket Endpoint for Real-Time Updates

WS /ws/realtime - Pushes sensor data to connected clients
at configurable intervals (default: 5 seconds).
"""

import asyncio
import json
import logging
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.database import SessionLocal
from app.services import appliance_service, sensor_service

logger = logging.getLogger(__name__)
router = APIRouter()

# Active WebSocket connections
active_connections: list[WebSocket] = []


@router.websocket("/ws/realtime")
async def websocket_realtime(websocket: WebSocket):
    """
    Real-time data WebSocket endpoint.

    Pushes latest sensor data to connected clients every 5 seconds.
    Used by Streamlit dashboard for live updates without polling.
    """
    await websocket.accept()
    active_connections.append(websocket)
    logger.info(f"WebSocket connected. Active connections: {len(active_connections)}")

    try:
        while True:
            # Fetch latest data
            db = SessionLocal()
            try:
                latest = sensor_service.get_latest_reading(db)
                appliances = appliance_service.get_all_current_states(db)

                data = {
                    "type": "sensor_update",
                    "timestamp": datetime.utcnow().isoformat(),
                    "sensor": latest or {},
                    "appliances": appliances.get("appliances", {}),
                    "total_power": appliances.get("total_power", 0),
                }

                await websocket.send_text(json.dumps(data, default=str))
            finally:
                db.close()

            # Wait 5 seconds before next push
            await asyncio.sleep(5)

    except WebSocketDisconnect:
        active_connections.remove(websocket)
        logger.info(
            f"WebSocket disconnected. Active connections: {len(active_connections)}"
        )
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        if websocket in active_connections:
            active_connections.remove(websocket)
