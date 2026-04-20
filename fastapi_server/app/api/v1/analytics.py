"""
Analytics Endpoints

GET /api/v1/analytics/power-statistics  - Power consumption analytics
GET /api/v1/analytics/cost-estimation   - Cost estimation with breakdown
GET /api/v1/analytics/peak-hours        - Peak usage hours analysis
"""

import logging

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models.schemas import (CostEstimationResponse, PeakHoursResponse,
                                PowerStatisticsResponse)
from app.services import analytics_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/power-statistics", response_model=PowerStatisticsResponse)
async def get_power_statistics(
    hours: int = Query(default=24, ge=1, le=720, description="Analysis period (hours)"),
    db: Session = Depends(get_db),
):
    """
    Get power consumption analytics.

    Returns total energy (kWh), average/peak/min power,
    and estimated cost for the specified period.
    """
    stats = analytics_service.get_power_statistics(db, hours=hours)
    return stats


@router.get("/cost-estimation", response_model=CostEstimationResponse)
async def get_cost_estimation(
    hours: int = Query(
        default=24, ge=1, le=720, description="Estimation period (hours)"
    ),
    db: Session = Depends(get_db),
):
    """
    Get energy cost estimation with per-appliance breakdown.

    Uses configured tariff rate (₹/kWh) to calculate costs.
    """
    estimation = analytics_service.get_cost_estimation(db, hours=hours)
    return estimation


@router.get("/peak-hours", response_model=PeakHoursResponse)
async def get_peak_hours(
    days: int = Query(default=7, ge=1, le=90, description="Analysis period (days)"),
    db: Session = Depends(get_db),
):
    """
    Analyze peak usage hours.

    Groups power consumption by hour of day to identify
    when power usage is highest and lowest.
    """
    analysis = analytics_service.get_peak_hours_analysis(db, days=days)
    return analysis
