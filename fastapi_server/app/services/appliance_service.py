"""
Appliance Service Module

Business logic for per-appliance data operations.
"""

import logging
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import InvalidApplianceError
from app.services import database_service

logger = logging.getLogger(__name__)


def validate_appliance(name: str) -> str:
    """Validate appliance name."""
    name = name.lower().strip()
    if name not in settings.APPLIANCE_NAMES:
        raise InvalidApplianceError(name)
    return name


def get_all_current_states(db: Session) -> Dict[str, Any]:
    """Get current state of all appliances."""
    appliances = database_service.get_latest_appliance_states(db)

    total_power = sum(a.get("power", 0) for a in appliances.values())

    # Get timestamp from any appliance that has data
    timestamp = None
    for a in appliances.values():
        if a.get("last_updated"):
            timestamp = a["last_updated"]
            break

    return {
        "appliances": appliances,
        "total_power": round(total_power, 2),
        "timestamp": timestamp,
    }


def get_appliance_history(
    db: Session,
    name: str,
    hours: int = 24,
    limit: int = 1000,
) -> List[Dict[str, Any]]:
    """Get history for a specific appliance."""
    name = validate_appliance(name)
    readings = database_service.get_appliance_history(
        db, name, hours=hours, limit=limit
    )

    return [
        {
            "id": r.id,
            "timestamp": r.timestamp,
            "appliance_name": r.appliance_name,
            "current": round(r.current or 0, 3),
            "power": round(r.power or 0, 2),
            "state": r.state or 0,
        }
        for r in readings
    ]


def get_appliance_statistics(
    db: Session,
    name: str,
    hours: int = 24,
) -> Dict[str, Any]:
    """Get statistics for a specific appliance."""
    name = validate_appliance(name)
    stats = database_service.get_appliance_statistics(db, name, hours=hours)

    estimated_cost = stats["total_energy_kwh"] * settings.TARIFF_RATE

    return {
        "appliance_name": name,
        "period": f"Last {hours} hour{'s' if hours > 1 else ''}",
        "avg_power": stats["avg_power"],
        "max_power": stats["max_power"],
        "min_power": stats["min_power"],
        "total_energy_kwh": stats["total_energy_kwh"],
        "estimated_cost": round(estimated_cost, 2),
        "on_time_hours": stats["on_time_hours"],
        "off_time_hours": stats["off_time_hours"],
        "total_readings": stats["total_readings"],
    }
