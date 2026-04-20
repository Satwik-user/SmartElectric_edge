"""
Sensor Data Endpoints

GET /api/v1/sensors/latest      - Latest sensor reading
GET /api/v1/sensors/history     - Historical sensor data
GET /api/v1/sensors/statistics  - Power statistics
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.exceptions import NoDataError
from app.dependencies import get_db
from app.models.schemas import SensorReadingResponse, SensorStatisticsResponse
from app.services import database_service, sensor_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/latest", response_model=SensorReadingResponse)
async def get_latest_sensor_reading(db: Session = Depends(get_db)):
    """
    Get the most recent sensor reading.

    Returns voltage, total current, total power,
    temperature, humidity, and motion status.
    """
    reading = sensor_service.get_latest_reading(db)
    if not reading:
        raise NoDataError("No sensor readings available yet. Is ESP32 publishing?")
    return reading


@router.get("/history", response_model=List[SensorReadingResponse])
async def get_sensor_history(
    hours: int = Query(default=24, ge=1, le=720, description="Hours of history"),
    limit: int = Query(default=500, ge=1, le=10000, description="Max records"),
    db: Session = Depends(get_db),
):
    """
    Get historical sensor readings.

    Query params:
    - hours: Number of hours to look back (1-720)
    - limit: Maximum number of records to return
    """
    readings = database_service.get_sensor_history(db, hours=hours, limit=limit)
    return readings


@router.get("/statistics", response_model=SensorStatisticsResponse)
async def get_sensor_statistics(
    hours: int = Query(
        default=24, ge=1, le=720, description="Statistics period (hours)"
    ),
    db: Session = Depends(get_db),
):
    """
    Get power consumption statistics for a given period.

    Returns average, max, min power, total energy (kWh),
    and estimated cost in INR.
    """
    stats = sensor_service.get_statistics(db, hours=hours)
    return stats
