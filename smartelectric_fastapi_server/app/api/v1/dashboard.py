"""
Dashboard API Endpoints

Provides aggregated data for dashboard visualization on Jetson Nano.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
from datetime import datetime, timedelta
import logging

from app.models.schemas import DashboardSummary, LoadClassification
from app.models.database import SensorReadingDB
from app.dependencies import get_db, get_sensor_manager
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get(
    "/summary",
    response_model=DashboardSummary,
    summary="Get dashboard summary",
    description="Comprehensive overview for main dashboard"
)
async def get_dashboard_summary(
    device_id: Optional[str] = Query(default=None, description="Device ID"),
    db: Session = Depends(get_db)
) -> DashboardSummary:
    """
    Get comprehensive dashboard summary.
    
    **Includes:**
    - Current load (latest reading)
    - Predicted next hour load (if ML enabled)
    - Load classification (Low/Normal/High)
    - Today's consumption & cost
    - Top energy consumers
    - System status
    
    **Refresh Rate:** Recommended every 5-15 seconds
    """
    try:
        if device_id is None:
            device_id = settings.DEVICE_ID
        
        # Get latest sensor reading
        latest_reading = db.query(SensorReadingDB).filter(
            SensorReadingDB.device_id == device_id
        ).order_by(SensorReadingDB.timestamp.desc()).first()
        
        if not latest_reading:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No data found for device {device_id}"
            )
        
        current_load = latest_reading.load_kw
        
        # Classify current load
        if current_load < settings.LOAD_THRESHOLD_LOW:
            classification = LoadClassification.LOW
        elif current_load < settings.LOAD_THRESHOLD_HIGH:
            classification = LoadClassification.NORMAL
        else:
            classification = LoadClassification.HIGH
        
        # Calculate today's consumption
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        
        today_stats = db.query(
            func.count(SensorReadingDB.id).label('count'),
            func.sum(SensorReadingDB.load_kw).label('total')
        ).filter(
            SensorReadingDB.device_id == device_id,
            SensorReadingDB.timestamp >= today_start
        ).first()
        
        # Convert to kWh (load_kw * reading_interval_hours)
        reading_interval_hours = settings.SENSOR_READING_INTERVAL / 3600.0
        today_consumption_kwh = float(today_stats.total * reading_interval_hours) if today_stats.total else 0
        
        # Calculate yesterday's consumption for comparison
        yesterday_start = today_start - timedelta(days=1)
        yesterday_stats = db.query(
            func.sum(SensorReadingDB.load_kw).label('total')
        ).filter(
            SensorReadingDB.device_id == device_id,
            SensorReadingDB.timestamp >= yesterday_start,
            SensorReadingDB.timestamp < today_start
        ).first()
        
        yesterday_consumption_kwh = float(yesterday_stats.total * reading_interval_hours) if yesterday_stats.total else 0
        
        # Calculate percentage change
        if yesterday_consumption_kwh > 0:
            consumption_change_percentage = ((today_consumption_kwh - yesterday_consumption_kwh) / yesterday_consumption_kwh) * 100
        else:
            consumption_change_percentage = 0
        
        # Calculate cost (example: $0.12 per kWh)
        cost_per_kwh = 0.12
        today_cost = today_consumption_kwh * cost_per_kwh
        
        # Find peak load today
        peak_reading = db.query(SensorReadingDB).filter(
            SensorReadingDB.device_id == device_id,
            SensorReadingDB.timestamp >= today_start
        ).order_by(SensorReadingDB.load_kw.desc()).first()
        
        peak_load_today_kw = peak_reading.load_kw if peak_reading else None
        peak_load_time = peak_reading.timestamp if peak_reading else None
        
        # Top consumers (mock data - replace with actual appliance monitoring)
        top_consumers = [
            {"appliance": "Total Load", "power_kw": current_load, "percentage": 100}
        ]
        
        # For future: if you have per-appliance monitoring via current sensors
        # top_consumers = get_appliance_breakdown(db, device_id)
        
        # Predicted next hour (simplified - use actual ML model if available)
        predicted_next_hour = current_load  # Default to current load
        
        # Active suggestions count (placeholder)
        active_suggestions = 0
        
        return DashboardSummary(
            current_load_kw=current_load,
            predicted_next_hour=predicted_next_hour,
            classification=classification,
            today_consumption_kwh=today_consumption_kwh,
            today_cost=today_cost,
            yesterday_consumption_kwh=yesterday_consumption_kwh,
            consumption_change_percentage=consumption_change_percentage,
            top_consumers=top_consumers,
            active_suggestions=active_suggestions,
            peak_load_today_kw=peak_load_today_kw,
            peak_load_time=peak_load_time,
            timestamp=datetime.utcnow()
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Dashboard summary failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/history",
    summary="Get historical load data",
    description="Time-series load data for charts"
)
async def get_load_history(
    device_id: Optional[str] = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168, description="Hours to look back"),
    interval: int = Query(default=15, ge=1, le=60, description="Aggregation interval (minutes)"),
    db: Session = Depends(get_db)
):
    """
    Get historical load data for visualization.
    
    **Parameters:**
    - device_id: Device identifier
    - hours: Number of hours to look back (default: 24, max: 168)
    - interval: Data point interval in minutes (default: 15)
    
    **Returns:**
    - Time-series data for charts
    """
    try:
        if device_id is None:
            device_id = settings.DEVICE_ID
        
        start_time = datetime.utcnow() - timedelta(hours=hours)
        
        # Query readings
        readings = db.query(SensorReadingDB).filter(
            SensorReadingDB.device_id == device_id,
            SensorReadingDB.timestamp >= start_time
        ).order_by(SensorReadingDB.timestamp.asc()).all()
        
        # Aggregate by interval if needed
        if interval > 1:
            # Group readings by interval
            aggregated = []
            current_bucket = []
            bucket_start = None
            
            for reading in readings:
                if bucket_start is None:
                    bucket_start = reading.timestamp
                
                # Check if reading belongs to current bucket
                if (reading.timestamp - bucket_start).total_seconds() < interval * 60:
                    current_bucket.append(reading)
                else:
                    # Calculate average for bucket
                    if current_bucket:
                        avg_load = sum(r.load_kw for r in current_bucket) / len(current_bucket)
                        aggregated.append({
                            "timestamp": bucket_start.isoformat(),
                            "load_kw": round(avg_load, 3)
                        })
                    
                    # Start new bucket
                    bucket_start = reading.timestamp
                    current_bucket = [reading]
            
            # Add last bucket
            if current_bucket:
                avg_load = sum(r.load_kw for r in current_bucket) / len(current_bucket)
                aggregated.append({
                    "timestamp": bucket_start.isoformat(),
                    "load_kw": round(avg_load, 3)
                })
            
            data = aggregated
        else:
            # Return all readings
            data = [
                {
                    "timestamp": r.timestamp.isoformat(),
                    "load_kw": r.load_kw
                }
                for r in readings
            ]
        
        return {
            "device_id": device_id,
            "period_hours": hours,
            "interval_minutes": interval,
            "data_points": len(data),
            "data": data
        }
        
    except Exception as e:
        logger.error(f"Load history query failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/realtime",
    summary="Get real-time dashboard data",
    description="Latest data for real-time dashboard updates"
)
async def get_realtime_data(
    sensor_manager = Depends(get_sensor_manager),
    db: Session = Depends(get_db)
):
    """
    Get real-time dashboard data.
    
    **Combines:**
    - Live sensor reading (directly from hardware)
    - Latest database statistics
    - System status
    
    **Use for:** Real-time dashboard that updates every few seconds
    """
    try:
        # Get live sensor reading
        live_reading = sensor_manager.read_all()
        
        # Get today's stats
        today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        today_stats = db.query(
            func.sum(SensorReadingDB.load_kw).label('total')
        ).filter(
            SensorReadingDB.device_id == settings.DEVICE_ID,
            SensorReadingDB.timestamp >= today_start
        ).first()
        
        reading_interval_hours = settings.SENSOR_READING_INTERVAL / 3600.0
        today_kwh = float(today_stats.total * reading_interval_hours) if today_stats.total else 0
        
        # Classify current load
        current_load = live_reading.get('load_kw', 0)
        if current_load < settings.LOAD_THRESHOLD_LOW:
            classification = "low"
        elif current_load < settings.LOAD_THRESHOLD_HIGH:
            classification = "normal"
        else:
            classification = "high"
        
        return {
            "timestamp": datetime.utcnow().isoformat(),
            "live_reading": {
                "load_kw": current_load,
                "voltage": live_reading.get('voltage'),
                "current": live_reading.get('current'),
                "temperature": live_reading.get('temperature'),
                "humidity": live_reading.get('humidity')
            },
            "classification": classification,
            "today_consumption_kwh": round(today_kwh, 2),
            "today_cost": round(today_kwh * 0.12, 2)
        }
        
    except Exception as e:
        logger.error(f"Real-time data failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )