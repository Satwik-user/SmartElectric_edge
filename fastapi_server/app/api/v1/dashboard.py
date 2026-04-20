"""
Dashboard Data Endpoints

GET /api/v1/dashboard/stats     - Aggregated dashboard statistics
GET /api/v1/dashboard/realtime  - Real-time update snapshot
"""

import logging
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models.schemas import (ApplianceState, DashboardStatsResponse,
                                RealtimeResponse)
from app.services import appliance_service, database_service, sensor_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/stats", response_model=DashboardStatsResponse)
async def get_dashboard_stats(db: Session = Depends(get_db)):
    """
    Get aggregated dashboard statistics.

    This is the primary endpoint called by the Streamlit dashboard.
    Returns everything needed for the home page in a single call:
    - Current power, voltage, temperature, humidity
    - Relay states for all 4 appliances
    - Per-appliance power breakdown
    - Device online status
    - Today's energy consumption and cost
    """
    # Latest sensor reading
    latest = sensor_service.get_latest_reading(db)

    # Appliance states
    appliances_data = appliance_service.get_all_current_states(db)
    appliance_states = {}
    for name, data in appliances_data.get("appliances", {}).items():
        appliance_states[name] = ApplianceState(
            name=data["name"],
            current=data["current"],
            power=data["power"],
            state=data["state"],
            state_label=data["state_label"],
            last_updated=data.get("last_updated"),
        )

    # Relay states
    relay_states = database_service.get_relay_status(db)

    # Device status
    device_status = database_service.get_device_status(db)
    device_online = database_service.is_device_online(db)

    # Today's energy
    today_energy = database_service.get_today_energy(db)
    from app.config import settings

    today_cost = round(today_energy * settings.TARIFF_RATE, 2)

    return DashboardStatsResponse(
        current_power=latest["total_power"] if latest else 0.0,
        current_voltage=latest["voltage"] if latest else 0.0,
        temperature=latest.get("temperature") if latest else None,
        humidity=latest.get("humidity") if latest else None,
        motion_detected=bool(latest.get("motion_detected")) if latest else False,
        relay_states=relay_states,
        appliances=appliance_states,
        device_online=device_online,
        device_ip=device_status.ip_address if device_status else None,
        device_uptime=device_status.uptime if device_status else None,
        today_energy_kwh=today_energy,
        today_cost=today_cost,
        last_update=latest["timestamp"] if latest else None,
    )


@router.get("/realtime", response_model=RealtimeResponse)
async def get_realtime_data(db: Session = Depends(get_db)):
    """
    Get a real-time data snapshot.

    Lighter than /stats - returns only the essentials
    for frequent polling (e.g., every 5 seconds).
    """
    latest = sensor_service.get_latest_reading(db)
    appliances_data = appliance_service.get_all_current_states(db)

    appliance_power = {
        name: data.get("power", 0.0)
        for name, data in appliances_data.get("appliances", {}).items()
    }

    return RealtimeResponse(
        power=latest["total_power"] if latest else 0.0,
        voltage=latest["voltage"] if latest else 0.0,
        temperature=latest.get("temperature") if latest else None,
        humidity=latest.get("humidity") if latest else None,
        appliances=appliance_power,
        timestamp=latest["timestamp"] if latest else datetime.utcnow(),
    )
