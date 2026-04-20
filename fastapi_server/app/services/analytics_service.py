"""
Analytics Service Module

Business logic for energy analytics, cost estimation, and peak hours analysis.
"""

import logging
from typing import Any, Dict, List

from sqlalchemy.orm import Session

from app.config import settings
from app.services import database_service

logger = logging.getLogger(__name__)


def get_power_statistics(db: Session, hours: int = 24) -> Dict[str, Any]:
    """Get comprehensive power statistics."""
    stats = database_service.get_sensor_statistics(db, hours=hours)
    estimated_cost = stats["total_energy_kwh"] * settings.TARIFF_RATE

    return {
        "period": f"Last {hours} hour{'s' if hours > 1 else ''}",
        "total_energy_kwh": stats["total_energy_kwh"],
        "avg_power_w": stats["avg_power"],
        "peak_power_w": stats["max_power"],
        "min_power_w": stats["min_power"],
        "estimated_cost_inr": round(estimated_cost, 2),
        "readings_count": stats["total_readings"],
    }


def get_cost_estimation(db: Session, hours: int = 24) -> Dict[str, Any]:
    """Get detailed cost estimation including per-appliance breakdown."""
    # Total energy
    stats = database_service.get_sensor_statistics(db, hours=hours)
    total_cost = stats["total_energy_kwh"] * settings.TARIFF_RATE

    # Per-appliance energy
    per_appliance_energy = database_service.get_per_appliance_energy(db, hours=hours)
    per_appliance_cost = {
        name: round(kwh * settings.TARIFF_RATE, 2)
        for name, kwh in per_appliance_energy.items()
    }

    return {
        "period": f"Last {hours} hour{'s' if hours > 1 else ''}",
        "total_energy_kwh": stats["total_energy_kwh"],
        "tariff_rate": settings.TARIFF_RATE,
        "estimated_cost": round(total_cost, 2),
        "per_appliance": per_appliance_cost,
        "currency": "INR",
    }


def get_peak_hours_analysis(db: Session, days: int = 7) -> Dict[str, Any]:
    """Analyze peak usage hours."""
    peak_data = database_service.get_peak_hours(db, days=days)

    if not peak_data:
        return {
            "peak_hours": [],
            "avg_peak_power": 0.0,
            "avg_offpeak_power": 0.0,
        }

    # Sort by average power to find peak hours
    sorted_data = sorted(peak_data, key=lambda x: x["avg_power"], reverse=True)

    # Top 6 hours are "peak"
    peak_threshold = len(sorted_data) // 4 if sorted_data else 0
    peak_hours_data = sorted_data[: max(peak_threshold, 1)]
    offpeak_hours_data = sorted_data[max(peak_threshold, 1) :]

    avg_peak = (
        sum(h["avg_power"] for h in peak_hours_data) / len(peak_hours_data)
        if peak_hours_data
        else 0
    )
    avg_offpeak = (
        sum(h["avg_power"] for h in offpeak_hours_data) / len(offpeak_hours_data)
        if offpeak_hours_data
        else 0
    )

    return {
        "peak_hours": peak_data,
        "avg_peak_power": round(avg_peak, 2),
        "avg_offpeak_power": round(avg_offpeak, 2),
    }
