"""
WebSocket API Endpoints

Real-time data streaming via WebSocket for Jetson Nano edge server.
"""

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from typing import List
import logging
import asyncio
import json
from datetime import datetime

logger = logging.getLogger(__name__)
router = APIRouter()


class ConnectionManager:
    """Manage WebSocket connections for edge device"""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        """Accept new WebSocket connection"""
        await websocket.accept()
        self.active_connections.append(websocket)
        logger.info(f"WebSocket connected. Total: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        """Remove WebSocket connection"""
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        logger.info(f"WebSocket disconnected. Total: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Broadcast message to all connected clients"""
        disconnected = []
        
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                logger.error(f"Broadcast failed: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected clients
        for connection in disconnected:
            self.disconnect(connection)


# Global connection manager
manager = ConnectionManager()


@router.websocket("/realtime")
async def websocket_realtime(websocket: WebSocket):
    """
    Real-time data streaming WebSocket.
    
    **Streams:**
    - Live sensor readings (every 5 seconds)
    - Relay state changes
    - System alerts
    
    **Usage (JavaScript):**
    ```javascript
    const ws = new WebSocket('ws://jetson-ip:5000/ws/realtime');
    
    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        console.log('Sensor data:', data);
    };
    ```
    """
    await manager.connect(websocket)
    
    try:
        # Send welcome message
        await websocket.send_json({
            "type": "connection",
            "status": "connected",
            "device_id": settings.DEVICE_ID,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        # Import sensor manager
        from app.hardware.sensor_manager import sensor_manager
        
        # Stream sensor data
        while True:
            try:
                # Read sensors
                readings = sensor_manager.read_all()
                
                # Send to client
                await websocket.send_json({
                    "type": "sensor_data",
                    "data": readings,
                    "timestamp": datetime.utcnow().isoformat()
                })
                
                # Wait before next reading
                await asyncio.sleep(5)  # Update every 5 seconds
                
            except Exception as e:
                logger.error(f"WebSocket stream error: {e}")
                break
    
    except WebSocketDisconnect:
        manager.disconnect(websocket)
        logger.info("WebSocket client disconnected")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        manager.disconnect(websocket)


# Helper function to broadcast sensor updates
async def broadcast_sensor_update(data: dict):
    """Broadcast sensor update to all WebSocket clients"""
    await manager.broadcast({
        "type": "sensor_update",
        "data": data,
        "timestamp": datetime.utcnow().isoformat()
    })


# Helper function to broadcast relay state changes
async def broadcast_relay_change(relay_id: int, state: bool):
    """Broadcast relay state change to all WebSocket clients"""
    await manager.broadcast({
        "type": "relay_change",
        "relay_id": relay_id,
        "state": "on" if state else "off",
        "timestamp": datetime.utcnow().isoformat()
    })