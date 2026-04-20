"""
Appliance Data Endpoints

GET /api/v1/appliances/all/current         - Current state of all appliances
GET /api/v1/appliances/{name}/history      - History for specific appliance
GET /api/v1/appliances/{name}/statistics   - Statistics for specific appliance
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models.schemas import (AllAppliancesResponse,
                                ApplianceReadingResponse,
                                ApplianceStatisticsResponse)
from app.services import appliance_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/all/current", response_model=AllAppliancesResponse)
async def get_all_appliances_current(db: Session = Depends(get_db)):
    """
    Get current state of all 4 appliances.

    Returns power, current, and ON/OFF state for:
    light, tv, fridge, fan
    """
    result = appliance_service.get_all_current_states(db)
    return result


@router.get("/{name}/history", response_model=List[ApplianceReadingResponse])
async def get_appliance_history(
    name: str = Path(description="Appliance name: light, tv, fridge, fan"),
    hours: int = Query(default=24, ge=1, le=720),
    limit: int = Query(default=500, ge=1, le=10000),
    db: Session = Depends(get_db),
):
    """
    Get historical readings for a specific appliance.

    Path params:
    - name: light, tv, fridge, or fan

    Query params:
    - hours: Hours of history (1-720)
    - limit: Max records
    """
    readings = appliance_service.get_appliance_history(
        db, name, hours=hours, limit=limit
    )
    return readings


@router.get("/{name}/statistics", response_model=ApplianceStatisticsResponse)
async def get_appliance_statistics(
    name: str = Path(description="Appliance name: light, tv, fridge, fan"),
    hours: int = Query(default=24, ge=1, le=720),
    db: Session = Depends(get_db),
):
    """
    Get statistics for a specific appliance.

    Returns avg/max/min power, energy (kWh), cost,
    and ON/OFF time estimates.
    """
    stats = appliance_service.get_appliance_statistics(db, name, hours=hours)
    return stats
