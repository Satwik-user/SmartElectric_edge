"""
Admin Endpoints

GET /api/v1/admin/system-info     - System information
GET /api/v1/admin/database-stats  - Database statistics
GET /api/v1/admin/mqtt-status     - MQTT connection status
"""

import logging

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_db, verify_api_key
from app.models.schemas import SystemInfoResponse
from app.services import database_service, mqtt_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/system-info", response_model=SystemInfoResponse)
async def get_system_info(_auth: bool = Depends(verify_api_key)):
    """
    Get system configuration info.

    Returns app name, version, environment, and key settings.
    """
    return SystemInfoResponse(
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        database_path=settings.DATABASE_PATH,
        mqtt_broker=f"{settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}",
        tariff_rate=settings.TARIFF_RATE,
        appliances=settings.APPLIANCE_NAMES,
    )


@router.get("/database-stats")
async def get_database_stats(
    db: Session = Depends(get_db),
    _auth: bool = Depends(verify_api_key),
):
    """
    Get database row counts for all tables.

    Useful for monitoring data growth and diagnosing issues.
    """
    counts = database_service.get_database_row_counts(db)
    return {
        "tables": counts,
        "total_rows": sum(counts.values()),
    }


@router.get("/mqtt-status")
async def get_mqtt_status(_auth: bool = Depends(verify_api_key)):
    """
    Get MQTT broker connection status.

    Shows whether FastAPI can publish commands to the MQTT broker.
    """
    return mqtt_service.get_mqtt_status()
