"""
Database Service - SQLite Optimized

CRUD operations optimized for SQLite on Jetson Nano.
"""

from sqlalchemy.orm import Session
from sqlalchemy import func, and_, desc, text
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
import logging

from app.models.database import (
    SensorReadingDB,
    ApplianceReadingDB,
    PredictionDB,
    AnalysisDB,
    ApplianceControlLogDB,
    EdgeDeviceDB,
    AlertDB
)
from app.models.schemas import SensorReading

logger = logging.getLogger(__name__)


class DatabaseService:
    """
    Database operations service optimized for SQLite on Jetson Nano.
    
    Lightweight CRUD operations with efficient indexing.
    """
    
    # ========================================================================
    # SENSOR READINGS
    # ========================================================================
    
    @staticmethod
    def create_sensor_reading(
        db: Session,
        reading: SensorReading
    ) -> SensorReadingDB:
        """Create single sensor reading"""
        try:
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
            return db_reading
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to create sensor reading: {e}")
            raise
    
    @staticmethod
    def create_sensor_readings_batch(
        db: Session,
        readings: List[SensorReading]
    ) -> int:
        """
        Batch insert sensor readings.
        
        Optimized for SQLite with bulk_save_objects.
        """
        try:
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
                for r in readings
            ]
            
            db.bulk_save_objects(db_readings)
            db.commit()
            
            logger.info(f"Batch inserted {len(db_readings)} readings")
            return len(db_readings)
            
        except Exception as e:
            db.rollback()
            logger.error(f"Batch insert failed: {e}")
            raise
    
    @staticmethod
    def get_sensor_readings(
        db: Session,
        device_id: str,
        start_time: datetime,
        end_time: datetime,
        limit: int = 1000
    ) -> List[SensorReadingDB]:
        """Get sensor readings for time range"""
        return db.query(SensorReadingDB).filter(
            SensorReadingDB.device_id == device_id,
            SensorReadingDB.timestamp >= start_time,
            SensorReadingDB.timestamp <= end_time
        ).order_by(SensorReadingDB.timestamp.desc()).limit(limit).all()
    
    @staticmethod
    def get_latest_sensor_reading(
        db: Session,
        device_id: str
    ) -> Optional[SensorReadingDB]:
        """Get most recent sensor reading"""
        return db.query(SensorReadingDB).filter(
            SensorReadingDB.device_id == device_id
        ).order_by(SensorReadingDB.timestamp.desc()).first()
    
    @staticmethod
    def get_sensor_statistics(
        db: Session,
        device_id: str,
        start_time: datetime,
        end_time: datetime
    ) -> Dict[str, float]:
        """Get aggregated sensor statistics"""
        try:
            stats = db.query(
                func.avg(SensorReadingDB.load_kw).label('avg'),
                func.min(SensorReadingDB.load_kw).label('min'),
                func.max(SensorReadingDB.load_kw).label('max'),
                func.sum(SensorReadingDB.load_kw).label('total'),
                func.count(SensorReadingDB.id).label('count')
            ).filter(
                SensorReadingDB.device_id == device_id,
                SensorReadingDB.timestamp >= start_time,
                SensorReadingDB.timestamp <= end_time
            ).first()
            
            return {
                'avg_load_kw': float(stats.avg) if stats.avg else 0,
                'min_load_kw': float(stats.min) if stats.min else 0,
                'max_load_kw': float(stats.max) if stats.max else 0,
                'total_load_kw': float(stats.total) if stats.total else 0,
                'reading_count': int(stats.count) if stats.count else 0
            }
        except Exception as e:
            logger.error(f"Statistics query failed: {e}")
            return {
                'avg_load_kw': 0,
                'min_load_kw': 0,
                'max_load_kw': 0,
                'total_load_kw': 0,
                'reading_count': 0
            }
    
    @staticmethod
    def delete_old_sensor_readings(
        db: Session,
        days: int = 30
    ) -> int:
        """
        Delete sensor readings older than specified days.
        
        Important for SQLite to prevent database bloat.
        """
        try:
            cutoff_date = datetime.utcnow() - timedelta(days=days)
            
            deleted = db.query(SensorReadingDB).filter(
                SensorReadingDB.timestamp < cutoff_date
            ).delete()
            
            db.commit()
            
            # Optimize SQLite database after deletion
            db.execute(text("VACUUM"))
            
            logger.info(f"Deleted {deleted} old sensor readings")
            return deleted
            
        except Exception as e:
            db.rollback()
            logger.error(f"Cleanup failed: {e}")
            raise
    
    @staticmethod
    def get_record_count(
        db: Session,
        device_id: Optional[str] = None
    ) -> int:
        """Get total count of sensor readings"""
        try:
            query = db.query(func.count(SensorReadingDB.id))
            
            if device_id:
                query = query.filter(SensorReadingDB.device_id == device_id)
            
            return query.scalar() or 0
        except Exception as e:
            logger.error(f"Count query failed: {e}")
            return 0
    
    # ========================================================================
    # APPLIANCE CONTROL LOGS
    # ========================================================================
    
    @staticmethod
    def create_control_log(
        db: Session,
        appliance_id: str,
        appliance_name: str,
        action: str,
        parameters: Optional[Dict] = None,
        success: bool = True,
        message: Optional[str] = None,
        triggered_by: str = "api"
    ) -> ApplianceControlLogDB:
        """Create appliance control log"""
        try:
            log_entry = ApplianceControlLogDB(
                appliance_id=appliance_id,
                appliance_name=appliance_name,
                action=action,
                parameters=parameters,
                requested_at=datetime.utcnow(),
                executed_at=datetime.utcnow() if success else None,
                success=success,
                message=message,
                triggered_by=triggered_by
            )
            db.add(log_entry)
            db.commit()
            db.refresh(log_entry)
            return log_entry
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to create control log: {e}")
            raise
    
    @staticmethod
    def get_control_logs(
        db: Session,
        appliance_id: Optional[str] = None,
        limit: int = 100
    ) -> List[ApplianceControlLogDB]:
        """Get appliance control logs"""
        query = db.query(ApplianceControlLogDB)
        
        if appliance_id:
            query = query.filter(ApplianceControlLogDB.appliance_id == appliance_id)
        
        return query.order_by(
            ApplianceControlLogDB.requested_at.desc()
        ).limit(limit).all()
    
    # ========================================================================
    # PREDICTIONS (Optional)
    # ========================================================================
    
    @staticmethod
    def create_prediction(
        db: Session,
        device_id: str,
        timestamp_predicted_for: datetime,
        predicted_load: float,
        confidence_lower: Optional[float] = None,
        confidence_upper: Optional[float] = None,
        model_version: str = "1.0.0"
    ) -> PredictionDB:
        """Create prediction record"""
        try:
            prediction = PredictionDB(
                device_id=device_id,
                timestamp_predicted_for=timestamp_predicted_for,
                prediction_horizon=4,
                predicted_load=predicted_load,
                confidence_lower=confidence_lower,
                confidence_upper=confidence_upper,
                model_version=model_version,
                inference_time_ms=0
            )
            db.add(prediction)
            db.commit()
            db.refresh(prediction)
            return prediction
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to create prediction: {e}")
            raise
    
    # ========================================================================
    # ALERTS
    # ========================================================================
    
    @staticmethod
    def create_alert(
        db: Session,
        alert_id: str,
        severity: str,
        title: str,
        message: str,
        device_id: Optional[str] = None,
        load_kw: Optional[float] = None
    ) -> AlertDB:
        """Create alert"""
        try:
            alert = AlertDB(
                alert_id=alert_id,
                severity=severity,
                title=title,
                message=message,
                device_id=device_id,
                load_kw=load_kw,
                acknowledged=False
            )
            db.add(alert)
            db.commit()
            db.refresh(alert)
            return alert
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to create alert: {e}")
            raise
    
    @staticmethod
    def get_active_alerts(
        db: Session,
        device_id: Optional[str] = None
    ) -> List[AlertDB]:
        """Get unacknowledged alerts"""
        query = db.query(AlertDB).filter(AlertDB.acknowledged == False)
        
        if device_id:
            query = query.filter(AlertDB.device_id == device_id)
        
        return query.order_by(AlertDB.created_at.desc()).all()
    
    @staticmethod
    def acknowledge_alert(
        db: Session,
        alert_id: str,
        acknowledged_by: str = "system"
    ):
        """Acknowledge alert"""
        try:
            alert = db.query(AlertDB).filter(AlertDB.alert_id == alert_id).first()
            
            if alert:
                alert.acknowledged = True
                alert.acknowledged_at = datetime.utcnow()
                alert.acknowledged_by = acknowledged_by
                db.commit()
        except Exception as e:
            db.rollback()
            logger.error(f"Failed to acknowledge alert: {e}")
    
    # ========================================================================
    # DATABASE MAINTENANCE
    # ========================================================================
    
    @staticmethod
    def optimize_database(db: Session):
        """
        Optimize SQLite database.
        
        Runs VACUUM to reclaim space and optimize indices.
        """
        try:
            db.execute(text("VACUUM"))
            db.execute(text("ANALYZE"))
            logger.info("✅ Database optimized (VACUUM + ANALYZE)")
        except Exception as e:
            logger.error(f"Database optimization failed: {e}")
    
    @staticmethod
    def get_database_size(db_path: str) -> Dict[str, Any]:
        """Get database file size"""
        import os
        
        try:
            if os.path.exists(db_path):
                size_bytes = os.path.getsize(db_path)
                size_mb = size_bytes / 1024 / 1024
                
                return {
                    "path": db_path,
                    "size_bytes": size_bytes,
                    "size_mb": round(size_mb, 2)
                }
            else:
                return {
                    "path": db_path,
                    "exists": False
                }
        except Exception as e:
            logger.error(f"Failed to get database size: {e}")
            return {"error": str(e)}