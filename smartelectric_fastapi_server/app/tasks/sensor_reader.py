"""
Background Sensor Reading Task

Continuously reads sensors at configured intervals and stores data to database.
Runs as an asyncio background task.
"""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional
import time

from app.config import settings
from app.core.database import SessionLocal
from app.models.database import SensorReadingDB
from app.hardware.sensor_manager import sensor_manager

logger = logging.getLogger(__name__)


class SensorReader:
    """
    Background task for continuous sensor reading.
    
    Features:
    - Reads sensors at configurable intervals
    - Stores data to SQLite database
    - Handles sensor errors gracefully
    - Publishes to MQTT (optional)
    - Broadcasts to WebSocket clients
    - Automatic recovery on failures
    - Performance monitoring
    """
    
    def __init__(self):
        """Initialize sensor reader"""
        self.running = False
        self.task: Optional[asyncio.Task] = None
        
        # Statistics
        self.read_count = 0
        self.error_count = 0
        self.last_read_time: Optional[datetime] = None
        self.last_success_time: Optional[datetime] = None
        self.total_read_time = 0.0
        
        # Configuration
        self.read_interval = settings.SENSOR_READING_INTERVAL
        
        logger.info("SensorReader initialized")
    
    async def start(self):
        """
        Start sensor reading loop.
        
        Creates and starts the background task.
        """
        if self.running:
            logger.warning("Sensor reader already running")
            return
        
        self.running = True
        self.task = asyncio.create_task(self._read_loop())
        
        logger.info(
            f"✅ Sensor reader started "
            f"(interval: {self.read_interval}s, "
            f"device: {settings.DEVICE_ID})"
        )
    
    async def stop(self):
        """
        Stop sensor reading loop.
        
        Gracefully cancels the background task.
        """
        self.running = False
        
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        
        logger.info("Sensor reader stopped")
    
    async def _read_loop(self):
        """
        Main sensor reading loop.
        
        Runs continuously until stopped.
        """
        logger.info("Sensor reading loop started")
        
        # Wait a bit before first read to allow system to stabilize
        await asyncio.sleep(2)
        
        while self.running:
            try:
                # Read sensors and store data
                await self._read_and_store()
                
                # Wait for next reading
                await asyncio.sleep(self.read_interval)
                
            except asyncio.CancelledError:
                logger.info("Sensor reading loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in sensor reading loop: {e}", exc_info=True)
                self.error_count += 1
                
                # Wait before retry
                await asyncio.sleep(5)
    
    async def _read_and_store(self):
        """
        Read sensors and store to database.
        
        Also publishes to MQTT and WebSocket if configured.
        """
        start_time = time.time()
        self.read_count += 1
        self.last_read_time = datetime.utcnow()
        
        try:
            # Read all sensors
            readings = sensor_manager.read_all()
            
            # Store to database
            stored = await self._store_reading(readings)
            
            if stored:
                self.last_success_time = datetime.utcnow()
                
                # Update timing statistics
                read_time = time.time() - start_time
                self.total_read_time += read_time
                
                logger.debug(
                    f"Sensor reading #{self.read_count}: "
                    f"Load={readings.get('load_kw', 0):.2f}kW, "
                    f"Temp={readings.get('temperature')}°C, "
                    f"Time={read_time*1000:.1f}ms"
                )
                
                # Publish to MQTT (if enabled)
                if settings.MQTT_ENABLED:
                    await self._publish_to_mqtt(readings)
                
                # Broadcast to WebSocket clients (if any connected)
                await self._broadcast_to_websocket(readings)
            
        except Exception as e:
            logger.error(f"Failed to read and store sensors: {e}")
            self.error_count += 1
    
    async def _store_reading(self, readings: dict) -> bool:
        """
        Store sensor reading to database.
        
        Args:
            readings: Sensor data dictionary
        
        Returns:
            True if successful
        """
        db = SessionLocal()
        try:
            db_reading = SensorReadingDB(
                device_id=readings['device_id'],
                timestamp=datetime.fromtimestamp(readings['timestamp']),
                load_kw=readings.get('load_kw', 0),
                voltage=readings.get('voltage'),
                current=readings.get('current'),
                power_factor=readings.get('power_factor'),
                frequency=readings.get('frequency'),
                temperature=readings.get('temperature'),
                humidity=readings.get('humidity')
            )
            
            db.add(db_reading)
            db.commit()
            
            return True
            
        except Exception as e:
            logger.error(f"Database storage failed: {e}")
            db.rollback()
            return False
        finally:
            db.close()
    
    async def _publish_to_mqtt(self, readings: dict):
        """
        Publish sensor data to MQTT.
        
        Args:
            readings: Sensor data dictionary
        """
        try:
            from app.core.mqtt_client import mqtt_client, publish_sensor_data
            
            if mqtt_client.is_connected():
                await publish_sensor_data(readings)
            
        except Exception as e:
            logger.debug(f"MQTT publish failed: {e}")
    
    async def _broadcast_to_websocket(self, readings: dict):
        """
        Broadcast sensor data to WebSocket clients.
        
        Args:
            readings: Sensor data dictionary
        """
        try:
            from app.api.websocket import broadcast_sensor_update
            await broadcast_sensor_update(readings)
        except Exception as e:
            logger.debug(f"WebSocket broadcast failed: {e}")
    
    def get_status(self) -> dict:
        """
        Get sensor reader status.
        
        Returns:
            Status dictionary with statistics
        """
        avg_read_time = (
            self.total_read_time / self.read_count * 1000
            if self.read_count > 0
            else 0
        )
        
        uptime = None
        if self.last_success_time and self.last_read_time:
            uptime = (self.last_read_time - self.last_success_time).total_seconds()
        
        return {
            "running": self.running,
            "read_interval_seconds": self.read_interval,
            "statistics": {
                "read_count": self.read_count,
                "error_count": self.error_count,
                "error_rate": (
                    self.error_count / self.read_count * 100
                    if self.read_count > 0
                    else 0
                ),
                "average_read_time_ms": round(avg_read_time, 2),
                "last_read": self.last_read_time.isoformat() if self.last_read_time else None,
                "last_success": self.last_success_time.isoformat() if self.last_success_time else None
            },
            "health": self._get_health_status()
        }
    
    def _get_health_status(self) -> str:
        """
        Determine health status based on error rate and recency.
        
        Returns:
            Health status: "healthy", "degraded", or "unhealthy"
        """
        if not self.running:
            return "stopped"
        
        # Check if we've had a recent successful read
        if self.last_success_time:
            time_since_success = (datetime.utcnow() - self.last_success_time).total_seconds()
            
            if time_since_success > self.read_interval * 5:
                return "unhealthy"  # No success in 5 intervals
        
        # Check error rate
        if self.read_count > 10:
            error_rate = self.error_count / self.read_count
            
            if error_rate > 0.5:
                return "unhealthy"
            elif error_rate > 0.2:
                return "degraded"
        
        return "healthy"
    
    async def force_read(self) -> dict:
        """
        Force immediate sensor reading (bypass interval).
        
        Returns:
            Sensor readings dictionary
        """
        logger.info("Force sensor reading triggered")
        
        try:
            readings = sensor_manager.read_all()
            await self._store_reading(readings)
            return readings
        except Exception as e:
            logger.error(f"Force read failed: {e}")
            raise


# Global sensor reader instance
sensor_reader = SensorReader()