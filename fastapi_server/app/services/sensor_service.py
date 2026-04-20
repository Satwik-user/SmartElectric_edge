"""
Sensor Service Module

Business logic for sensor data retrieval and processing.
"""

import logging
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.services import database_service

logger = logging.getLogger(__name__)


def get_latest_reading(db: Session) -> Optional[Dict[str, Any]]:
    """Get the latest sensor reading as a dictionary."""
    reading = database_service.get_latest_sensor_reading(db)
    if not reading:
        return None

    return {
        "id": reading.id,
        "timestamp": reading.timestamp,
        "voltage": reading.voltage,
        "total_current": round(reading.total_current or 0, 3),
        "total_power": round(reading.total_power or 0, 2),
        "temperature": round(reading.temperature, 1) if reading.temperature else None,
        "humidity": round(reading.humidity, 1) if reading.humidity else None,
        "motion_detected": reading.motion_detected or 0,
    }


def get_statistics(db: Session, hours: int = 24) -> Dict[str, Any]:
    """Get sensor statistics for a given period."""
    stats = database_service.get_sensor_statistics(db, hours=hours)

    # Calculate cost
    estimated_cost = stats["total_energy_kwh"] * settings.TARIFF_RATE

    period_label = f"Last {hours} hour{'s' if hours > 1 else ''}"

    return {
        "period": period_label,
        "avg_power": stats["avg_power"],
        "max_power": stats["max_power"],
        "min_power": stats["min_power"],
        "avg_temperature": stats["avg_temperature"],
        "avg_humidity": stats["avg_humidity"],
        "total_readings": stats["total_readings"],
        "total_energy_kwh": stats["total_energy_kwh"],
        "estimated_cost": round(estimated_cost, 2),
    }
