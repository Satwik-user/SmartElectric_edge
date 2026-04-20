"""
Health Check Endpoint

GET /health - System health status including database, MQTT, and device.
"""

import logging
import time
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.core.mqtt_client import mqtt_manager
from app.dependencies import get_db
from app.models.schemas import HealthResponse
from app.services import database_service

logger = logging.getLogger(__name__)
router = APIRouter()

# Track server start time
_start_time = time.time()


@router.get("/health", response_model=HealthResponse)
async def health_check(db: Session = Depends(get_db)):
    """
    System health check.

    Returns status of:
    - Database connectivity
    - MQTT broker connection
    - ESP32 device status
    """
    # Check database
    try:
        reading = database_service.get_latest_sensor_reading(db)
        db_status = "connected" if reading is not None else "empty"
    except Exception as e:
        db_status = f"error: {str(e)}"

    # Check MQTT
    mqtt_status = "connected" if mqtt_manager.is_connected else "disconnected"

    # Check device
    device_online = database_service.is_device_online(db, timeout_seconds=60)
    device_status = "online" if device_online else "offline"

    # Overall status
    overall = "healthy"
    if db_status.startswith("error"):
        overall = "degraded"
    if mqtt_status == "disconnected":
        overall = "degraded"

    return HealthResponse(
        status=overall,
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        database=db_status,
        mqtt=mqtt_status,
        device=device_status,
        uptime_seconds=int(time.time() - _start_time),
        timestamp=datetime.utcnow(),
    )
