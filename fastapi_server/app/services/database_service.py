"""
Database Service Module

Provides CRUD operations for all database tables.
All database queries are centralized here for clean separation.
"""

import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, desc, extract, func
from sqlalchemy.orm import Session

from app.config import settings
from app.models.database import (ApplianceReading, DeviceStatus, RelayEvent,
                                 SensorReading)

logger = logging.getLogger(__name__)


# ============================================================
# SENSOR READINGS
# ============================================================


def get_latest_sensor_reading(db: Session) -> Optional[SensorReading]:
    """Get the most recent sensor reading."""
    return db.query(SensorReading).order_by(desc(SensorReading.timestamp)).first()


def get_sensor_history(
    db: Session,
    hours: int = 24,
    limit: int = 1000,
) -> List[SensorReading]:
    """Get sensor readings for the last N hours."""
    since = datetime.utcnow() - timedelta(hours=hours)
    return (
        db.query(SensorReading)
        .filter(SensorReading.timestamp >= since)
        .order_by(desc(SensorReading.timestamp))
        .limit(limit)
        .all()
    )


def get_sensor_statistics(
    db: Session,
    hours: int = 24,
) -> Dict[str, Any]:
    """Calculate statistics for sensor readings over a period."""
    since = datetime.utcnow() - timedelta(hours=hours)

    result = (
        db.query(
            func.avg(SensorReading.total_power).label("avg_power"),
            func.max(SensorReading.total_power).label("max_power"),
            func.min(SensorReading.total_power).label("min_power"),
            func.avg(SensorReading.temperature).label("avg_temp"),
            func.avg(SensorReading.humidity).label("avg_humidity"),
            func.count(SensorReading.id).label("count"),
        )
        .filter(SensorReading.timestamp >= since)
        .first()
    )

    if not result or result.count == 0:
        return {
            "avg_power": 0.0,
            "max_power": 0.0,
            "min_power": 0.0,
            "avg_temperature": None,
            "avg_humidity": None,
            "total_readings": 0,
            "total_energy_kwh": 0.0,
        }

    # Calculate energy: avg_power (W) × hours / 1000 = kWh
    total_energy_kwh = (result.avg_power or 0) * hours / 1000

    return {
        "avg_power": round(result.avg_power or 0, 2),
        "max_power": round(result.max_power or 0, 2),
        "min_power": round(result.min_power or 0, 2),
        "avg_temperature": round(result.avg_temp, 1) if result.avg_temp else None,
        "avg_humidity": round(result.avg_humidity, 1) if result.avg_humidity else None,
        "total_readings": result.count,
        "total_energy_kwh": round(total_energy_kwh, 4),
    }


# ============================================================
# APPLIANCE READINGS
# ============================================================


def get_latest_appliance_states(db: Session) -> Dict[str, Dict[str, Any]]:
    """
    Get the latest reading for each appliance.
    Returns a dict keyed by appliance name.
    """
    appliances = {}
    for name in settings.APPLIANCE_NAMES:
        reading = (
            db.query(ApplianceReading)
            .filter(ApplianceReading.appliance_name == name)
            .order_by(desc(ApplianceReading.timestamp))
            .first()
        )
        if reading:
            appliances[name] = {
                "name": name,
                "current": round(reading.current or 0, 3),
                "power": round(reading.power or 0, 2),
                "state": reading.state or 0,
                "state_label": "ON" if reading.state else "OFF",
                "last_updated": reading.timestamp,
            }
        else:
            appliances[name] = {
                "name": name,
                "current": 0.0,
                "power": 0.0,
                "state": 0,
                "state_label": "OFF",
                "last_updated": None,
            }

    return appliances


def get_appliance_history(
    db: Session,
    appliance_name: str,
    hours: int = 24,
    limit: int = 1000,
) -> List[ApplianceReading]:
    """Get history for a specific appliance."""
    since = datetime.utcnow() - timedelta(hours=hours)
    return (
        db.query(ApplianceReading)
        .filter(
            and_(
                ApplianceReading.appliance_name == appliance_name,
                ApplianceReading.timestamp >= since,
            )
        )
        .order_by(desc(ApplianceReading.timestamp))
        .limit(limit)
        .all()
    )


def get_appliance_statistics(
    db: Session,
    appliance_name: str,
    hours: int = 24,
) -> Dict[str, Any]:
    """Calculate statistics for a specific appliance."""
    since = datetime.utcnow() - timedelta(hours=hours)

    result = (
        db.query(
            func.avg(ApplianceReading.power).label("avg_power"),
            func.max(ApplianceReading.power).label("max_power"),
            func.min(ApplianceReading.power).label("min_power"),
            func.count(ApplianceReading.id).label("count"),
            func.sum(ApplianceReading.state).label("on_count"),
        )
        .filter(
            and_(
                ApplianceReading.appliance_name == appliance_name,
                ApplianceReading.timestamp >= since,
            )
        )
        .first()
    )

    if not result or result.count == 0:
        return {
            "avg_power": 0.0,
            "max_power": 0.0,
            "min_power": 0.0,
            "total_energy_kwh": 0.0,
            "on_count": 0,
            "off_count": 0,
            "total_readings": 0,
        }

    total_energy_kwh = (result.avg_power or 0) * hours / 1000
    on_count = result.on_count or 0
    off_count = result.count - on_count

    # Estimate on/off time based on reading intervals (~5 sec each)
    reading_interval_hours = 5 / 3600
    on_time = on_count * reading_interval_hours
    off_time = off_count * reading_interval_hours

    return {
        "avg_power": round(result.avg_power or 0, 2),
        "max_power": round(result.max_power or 0, 2),
        "min_power": round(result.min_power or 0, 2),
        "total_energy_kwh": round(total_energy_kwh, 4),
        "on_time_hours": round(on_time, 2),
        "off_time_hours": round(off_time, 2),
        "total_readings": result.count,
    }


# ============================================================
# RELAY EVENTS
# ============================================================


def log_relay_event(
    db: Session,
    relay_name: str,
    state: int,
    source: str = "api",
) -> RelayEvent:
    """Log a relay control event."""
    event = RelayEvent(
        relay_name=relay_name,
        state=state,
        source=source,
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    logger.info(
        f"Relay event logged: {relay_name} → {'ON' if state else 'OFF'} (source={source})"
    )
    return event


def get_relay_status(db: Session) -> Dict[str, bool]:
    """
    Get the latest relay state for each appliance
    from the most recent relay events.
    """
    relay_states = {}
    for name in settings.APPLIANCE_NAMES:
        event = (
            db.query(RelayEvent)
            .filter(RelayEvent.relay_name == name)
            .order_by(desc(RelayEvent.timestamp))
            .first()
        )
        relay_states[name] = bool(event.state) if event else False

    return relay_states


def get_relay_history(
    db: Session,
    relay_name: Optional[str] = None,
    limit: int = 100,
) -> List[RelayEvent]:
    """Get relay control event history."""
    query = db.query(RelayEvent)
    if relay_name:
        query = query.filter(RelayEvent.relay_name == relay_name)
    return query.order_by(desc(RelayEvent.timestamp)).limit(limit).all()


# ============================================================
# DEVICE STATUS
# ============================================================


def get_device_status(db: Session) -> Optional[DeviceStatus]:
    """Get the latest device status."""
    return db.query(DeviceStatus).order_by(desc(DeviceStatus.timestamp)).first()


def is_device_online(db: Session, timeout_seconds: int = 30) -> bool:
    """
    Check if ESP32 is online based on the last status update.
    Considers offline if no update in the last `timeout_seconds`.
    """
    status = get_device_status(db)
    if not status:
        return False

    if status.status != "connected":
        return False

    # Check if last status is recent
    if status.timestamp:
        age = (datetime.utcnow() - status.timestamp).total_seconds()
        return age < timeout_seconds

    return False


# ============================================================
# ANALYTICS QUERIES
# ============================================================


def get_today_energy(db: Session) -> float:
    """Get total energy consumed today in kWh."""
    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)

    result = (
        db.query(func.avg(SensorReading.total_power).label("avg_power"))
        .filter(SensorReading.timestamp >= today_start)
        .first()
    )

    if not result or result.avg_power is None:
        return 0.0

    # Hours elapsed today
    hours_elapsed = (datetime.utcnow() - today_start).total_seconds() / 3600
    return round((result.avg_power * hours_elapsed) / 1000, 4)


def get_peak_hours(db: Session, days: int = 7) -> List[Dict[str, Any]]:
    """
    Analyze power consumption by hour of day
    to identify peak usage hours.
    """
    since = datetime.utcnow() - timedelta(days=days)

    # Group by hour and calculate average power
    results = (
        db.query(
            extract("hour", SensorReading.timestamp).label("hour"),
            func.avg(SensorReading.total_power).label("avg_power"),
            func.max(SensorReading.total_power).label("max_power"),
            func.count(SensorReading.id).label("readings"),
        )
        .filter(SensorReading.timestamp >= since)
        .group_by(extract("hour", SensorReading.timestamp))
        .order_by(extract("hour", SensorReading.timestamp))
        .all()
    )

    return [
        {
            "hour": int(r.hour),
            "avg_power": round(r.avg_power or 0, 2),
            "max_power": round(r.max_power or 0, 2),
            "readings": r.readings,
        }
        for r in results
    ]


def get_per_appliance_energy(
    db: Session,
    hours: int = 24,
) -> Dict[str, float]:
    """Get energy consumption per appliance in kWh."""
    since = datetime.utcnow() - timedelta(hours=hours)
    energy = {}

    for name in settings.APPLIANCE_NAMES:
        result = (
            db.query(
                func.avg(ApplianceReading.power).label("avg_power"),
            )
            .filter(
                and_(
                    ApplianceReading.appliance_name == name,
                    ApplianceReading.timestamp >= since,
                )
            )
            .first()
        )

        avg_power = result.avg_power if result and result.avg_power else 0
        energy[name] = round((avg_power * hours) / 1000, 4)

    return energy


def get_database_row_counts(db: Session) -> Dict[str, int]:
    """Get row counts for all tables (admin use)."""
    return {
        "sensor_readings": db.query(SensorReading).count(),
        "appliance_readings": db.query(ApplianceReading).count(),
        "relay_events": db.query(RelayEvent).count(),
        "device_status": db.query(DeviceStatus).count(),
    }
