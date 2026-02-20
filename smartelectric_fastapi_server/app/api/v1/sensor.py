"""
Sensor Data API Endpoints

Handles sensor data management on Jetson Nano edge device.
"""

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Query
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
import logging

from app.models.schemas import SensorReading, BatchSensorData
from app.models.database import SensorReadingDB
from app.dependencies import get_db, get_sensor_manager
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post(
    "/reading",
    status_code=status.HTTP_201_CREATED,
    summary="Submit single sensor reading",
    description="Store a single sensor reading to local database"
)
async def submit_sensor_reading(
    reading: SensorReading,
    db: Session = Depends(get_db)
):
    """
    Submit a single sensor reading.
    
    **Note:** On Jetson, sensors are read automatically by background task.
    This endpoint is primarily for manual data injection or testing.
    
    **Data Flow:**
    1. Validate reading
    2. Store in SQLite database
    3. Return confirmation
    """
    try:
        logger.debug(f"Manual sensor reading submitted: {reading.device_id}")
        
        # Store in database
        db_reading = SensorReadingDB(
            device_id=reading.device_id,
            timestamp=reading.timestamp,
            load_kw=reading.load_kw,
            voltage=reading.voltage,
            current=reading.current,
            power_factor=reading.power_factor,
            frequency=reading.frequency,
            temperature=reading.temperature,
            humidity=reading.humidity
        )
        db.add(db_reading)
        db.commit()
        db.refresh(db_reading)
        
        logger.info(
            f"Sensor reading stored: {reading.device_id} | "
            f"Load: {reading.load_kw:.2f} kW | "
            f"ID: {db_reading.id}"
        )
        
        return {
            "status": "success",
            "message": "Sensor reading stored successfully",
            "id": db_reading.id,
            "device_id": reading.device_id,
            "timestamp": reading.timestamp
        }
        
    except Exception as e:
        logger.error(f"Failed to store sensor reading: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to store reading: {str(e)}"
        )


@router.post(
    "/batch",
    status_code=status.HTTP_201_CREATED,
    summary="Submit batch sensor readings",
    description="Store multiple sensor readings in bulk"
)
async def submit_batch_readings(
    batch: BatchSensorData,
    db: Session = Depends(get_db)
):
    """
    Submit batch sensor readings.
    
    **Use Cases:**
    - Historical data import
    - Bulk testing
    - Data recovery
    
    **Limits:**
    - Max 1000 readings per batch
    """
    try:
        if len(batch.readings) > 1000:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Batch size exceeds limit of 1000 readings"
            )
        
        logger.info(f"Processing batch of {len(batch.readings)} readings from {batch.source}")
        
        # Bulk insert
        db_readings = [
            SensorReadingDB(
                device_id=r.device_id,
                timestamp=r.timestamp,
                load_kw=r.load_kw,
                voltage=r.voltage,
                current=r.current,
                power_factor=r.power_factor,
                frequency=r.frequency,
                temperature=r.temperature,
                humidity=r.humidity
            )
            for r in batch.readings
        ]
        
        db.bulk_save_objects(db_readings)
        db.commit()
        
        logger.info(f"Batch insert completed: {len(batch.readings)} readings")
        
        return {
            "status": "success",
            "message": f"Stored {len(batch.readings)} readings",
            "source": batch.source,
            "count": len(batch.readings)
        }
        
    except Exception as e:
        logger.error(f"Batch insert failed: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/latest",
    summary="Get latest sensor reading",
    description="Get most recent reading from database"
)
async def get_latest_reading(
    device_id: str = Query(default=None, description="Device ID (defaults to this device)"),
    db: Session = Depends(get_db)
):
    """
    Get latest sensor reading.
    
    **Parameters:**
    - device_id: Device identifier (optional, defaults to this Jetson device)
    
    **Returns:**
    - Latest sensor reading with age
    """
    try:
        if device_id is None:
            device_id = settings.DEVICE_ID
        
        reading = db.query(SensorReadingDB).filter(
            SensorReadingDB.device_id == device_id
        ).order_by(SensorReadingDB.timestamp.desc()).first()
        
        if not reading:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No readings found for device {device_id}"
            )
        
        age_seconds = (datetime.utcnow() - reading.timestamp).total_seconds()
        
        return {
            "device_id": reading.device_id,
            "timestamp": reading.timestamp,
            "load_kw": reading.load_kw,
            "voltage": reading.voltage,
            "current": reading.current,
            "power_factor": reading.power_factor,
            "frequency": reading.frequency,
            "temperature": reading.temperature,
            "humidity": reading.humidity,
            "age_seconds": age_seconds,
            "is_stale": age_seconds > 60  # Stale if older than 1 minute
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get latest reading: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/current",
    summary="Get current sensor reading (live)",
    description="Read sensors directly (bypasses database)"
)
async def get_current_reading(
    sensor_manager = Depends(get_sensor_manager)
):
    """
    Get current sensor reading directly from hardware.
    
    **Note:** This reads sensors immediately, bypassing the database.
    Use this for real-time monitoring.
    
    **Returns:**
    - Fresh sensor readings
    """
    try:
        readings = sensor_manager.read_all()
        
        return {
            "status": "success",
            "source": "live_hardware",
            "readings": readings,
            "timestamp": datetime.utcnow()
        }
        
    except Exception as e:
        logger.error(f"Failed to read sensors: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to read sensors: {str(e)}"
        )


@router.get(
    "/history",
    summary="Get sensor reading history",
    description="Query historical sensor data from local database"
)
async def get_sensor_history(
    device_id: Optional[str] = Query(default=None, description="Device ID"),
    start_time: Optional[datetime] = Query(default=None, description="Start time"),
    end_time: Optional[datetime] = Query(default=None, description="End time"),
    hours: int = Query(default=24, description="Hours to look back (if times not specified)"),
    limit: int = Query(default=1000, ge=1, le=10000, description="Max records"),
    db: Session = Depends(get_db)
):
    """
    Query sensor reading history.
    
    **Query Options:**
    1. Specify start_time and end_time
    2. Specify hours to look back
    
    **Parameters:**
    - device_id: Device identifier (optional)
    - start_time: Start timestamp
    - end_time: End timestamp
    - hours: Hours to look back (default: 24)
    - limit: Max records (default: 1000, max: 10000)
    
    **Returns:**
    - List of sensor readings
    """
    try:
        if device_id is None:
            device_id = settings.DEVICE_ID
        
        # Determine time range
        if start_time is None or end_time is None:
            end_time = datetime.utcnow()
            start_time = end_time - timedelta(hours=hours)
        
        # Query readings
        readings = db.query(SensorReadingDB).filter(
            SensorReadingDB.device_id == device_id,
            SensorReadingDB.timestamp >= start_time,
            SensorReadingDB.timestamp <= end_time
        ).order_by(SensorReadingDB.timestamp.desc()).limit(limit).all()
        
        logger.info(f"Retrieved {len(readings)} readings for {device_id}")
        
        return {
            "device_id": device_id,
            "start_time": start_time,
            "end_time": end_time,
            "count": len(readings),
            "readings": [
                {
                    "id": r.id,
                    "timestamp": r.timestamp,
                    "load_kw": r.load_kw,
                    "voltage": r.voltage,
                    "current": r.current,
                    "power_factor": r.power_factor,
                    "frequency": r.frequency,
                    "temperature": r.temperature,
                    "humidity": r.humidity
                }
                for r in readings
            ]
        }
        
    except Exception as e:
        logger.error(f"History query failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/statistics",
    summary="Get sensor statistics",
    description="Get aggregated statistics for time period"
)
async def get_sensor_statistics(
    device_id: Optional[str] = Query(default=None),
    hours: int = Query(default=24, ge=1, le=168, description="Hours to analyze (max: 168 = 1 week)"),
    db: Session = Depends(get_db)
):
    """
    Get aggregated sensor statistics.
    
    **Parameters:**
    - device_id: Device identifier (optional)
    - hours: Hours to analyze (default: 24, max: 168)
    
    **Returns:**
    - Aggregated statistics (avg, min, max, total)
    """
    try:
        from sqlalchemy import func
        
        if device_id is None:
            device_id = settings.DEVICE_ID
        
        start_time = datetime.utcnow() - timedelta(hours=hours)
        
        # Query statistics
        stats = db.query(
            func.count(SensorReadingDB.id).label('count'),
            func.avg(SensorReadingDB.load_kw).label('avg_load'),
            func.min(SensorReadingDB.load_kw).label('min_load'),
            func.max(SensorReadingDB.load_kw).label('max_load'),
            func.sum(SensorReadingDB.load_kw).label('sum_load'),
            func.avg(SensorReadingDB.voltage).label('avg_voltage'),
            func.avg(SensorReadingDB.temperature).label('avg_temperature'),
            func.avg(SensorReadingDB.humidity).label('avg_humidity')
        ).filter(
            SensorReadingDB.device_id == device_id,
            SensorReadingDB.timestamp >= start_time
        ).first()
        
        # Calculate total consumption (kWh)
        # Assuming readings every 5 seconds: 5s = 5/3600 hours
        reading_interval_hours = settings.SENSOR_READING_INTERVAL / 3600.0
        total_consumption_kwh = float(stats.sum_load * reading_interval_hours) if stats.sum_load else 0
        
        return {
            "device_id": device_id,
            "period_hours": hours,
            "start_time": start_time,
            "end_time": datetime.utcnow(),
            "statistics": {
                "reading_count": int(stats.count) if stats.count else 0,
                "load": {
                    "average_kw": float(stats.avg_load) if stats.avg_load else 0,
                    "min_kw": float(stats.min_load) if stats.min_load else 0,
                    "max_kw": float(stats.max_load) if stats.max_load else 0,
                    "total_consumption_kwh": round(total_consumption_kwh, 2)
                },
                "voltage": {
                    "average_v": float(stats.avg_voltage) if stats.avg_voltage else 0
                },
                "environment": {
                    "average_temperature_c": float(stats.avg_temperature) if stats.avg_temperature else None,
                    "average_humidity_percent": float(stats.avg_humidity) if stats.avg_humidity else None
                }
            }
        }
        
    except Exception as e:
        logger.error(f"Statistics query failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.delete(
    "/cleanup",
    summary="Cleanup old sensor data",
    description="Delete sensor readings older than retention period"
)
async def cleanup_old_data(
    days: int = Query(default=None, description="Days to keep (defaults to config)"),
    db: Session = Depends(get_db)
):
    """
    Cleanup old sensor data.
    
    **Parameters:**
    - days: Days to keep (optional, defaults to DATA_RETENTION_DAYS from config)
    
    **Returns:**
    - Count of deleted records
    """
    try:
        if days is None:
            days = settings.DATA_RETENTION_DAYS
        
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        deleted = db.query(SensorReadingDB).filter(
            SensorReadingDB.timestamp < cutoff_date
        ).delete()
        
        db.commit()
        
        logger.info(f"Deleted {deleted} readings older than {days} days")
        
        return {
            "status": "success",
            "deleted_count": deleted,
            "cutoff_date": cutoff_date,
            "retention_days": days
        }
        
    except Exception as e:
        logger.error(f"Cleanup failed: {e}")
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get(
    "/count",
    summary="Get record count",
    description="Get total count of sensor readings"
)
async def get_record_count(
    device_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db)
):
    """Get total count of sensor readings in database"""
    try:
        from sqlalchemy import func
        
        query = db.query(func.count(SensorReadingDB.id))
        
        if device_id:
            query = query.filter(SensorReadingDB.device_id == device_id)
        
        count = query.scalar()
        
        return {
            "device_id": device_id or "all",
            "total_readings": count,
            "max_buffer": settings.BUFFER_MAX_RECORDS,
            "buffer_usage_percent": round((count / settings.BUFFER_MAX_RECORDS) * 100, 1) if settings.BUFFER_MAX_RECORDS > 0 else 0
        }
        
    except Exception as e:
        logger.error(f"Count query failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )