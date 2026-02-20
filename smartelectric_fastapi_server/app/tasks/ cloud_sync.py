"""
Cloud Sync Background Task

Periodically syncs buffered sensor data to cloud server.
Alternative implementation to cloud_sync_service.py for task module.
"""

import asyncio
import logging
import requests
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import json

from app.config import settings
from app.core.database import SessionLocal
from app.models.database import SensorReadingDB

logger = logging.getLogger(__name__)


class CloudSyncTask:
    """
    Background task for cloud data synchronization.
    
    Features:
    - Periodic sync to cloud API
    - Batched uploads (efficient)
    - Retry on failures
    - Tracks last sync timestamp
    - Handles network issues gracefully
    - Statistics and monitoring
    
    This can be used instead of or alongside cloud_sync_service.py
    """
    
    def __init__(self):
        """Initialize cloud sync task"""
        self.running = False
        self.task: Optional[asyncio.Task] = None
        
        # Sync state
        self.last_sync_time: Optional[datetime] = None
        self.last_sync_timestamp: Optional[datetime] = None
        self.last_error: Optional[str] = None
        
        # Statistics
        self.sync_count = 0
        self.total_records_synced = 0
        self.error_count = 0
        self.consecutive_errors = 0
        
        # Configuration
        self.sync_interval = settings.CLOUD_SYNC_INTERVAL
        self.batch_size = 1000
        self.max_retries = 3
        
        logger.info("CloudSyncTask initialized")
    
    async def start(self):
        """
        Start cloud sync loop.
        
        Only starts if cloud sync is enabled in configuration.
        """
        if not settings.CLOUD_SYNC_ENABLED:
            logger.info("Cloud sync disabled in configuration")
            return
        
        if not settings.CLOUD_API_URL or not settings.CLOUD_API_KEY:
            logger.warning("Cloud API not configured. Sync disabled.")
            return
        
        if self.running:
            logger.warning("Cloud sync already running")
            return
        
        self.running = True
        self.task = asyncio.create_task(self._sync_loop())
        
        logger.info(
            f"✅ Cloud sync started "
            f"(URL: {settings.CLOUD_API_URL}, "
            f"Interval: {self.sync_interval}s, "
            f"Batch: {self.batch_size})"
        )
    
    async def stop(self):
        """Stop cloud sync loop"""
        self.running = False
        
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        
        logger.info("Cloud sync stopped")
    
    async def _sync_loop(self):
        """
        Main cloud sync loop.
        
        Runs continuously until stopped.
        """
        logger.info("Cloud sync loop started")
        
        # Wait before first sync to allow data collection
        initial_delay = min(30, self.sync_interval)
        await asyncio.sleep(initial_delay)
        
        while self.running:
            try:
                # Perform sync
                await self._sync_data()
                
                # Wait for next sync
                await asyncio.sleep(self.sync_interval)
                
            except asyncio.CancelledError:
                logger.info("Cloud sync loop cancelled")
                break
            except Exception as e:
                logger.error(f"Error in cloud sync loop: {e}", exc_info=True)
                self.error_count += 1
                self.consecutive_errors += 1
                
                # Exponential backoff on consecutive errors
                backoff = min(300, 60 * (2 ** min(self.consecutive_errors - 1, 3)))
                logger.warning(f"Backing off for {backoff}s after error")
                await asyncio.sleep(backoff)
    
    async def _sync_data(self):
        """
        Sync data to cloud server.
        
        Retrieves unsynced data from database and uploads to cloud API.
        """
        try:
            # Get unsynced data
            data = self._get_unsynced_data()
            
            if not data:
                logger.debug("No new data to sync")
                return
            
            logger.info(f"Syncing {len(data)} records to cloud...")
            
            # Upload to cloud
            success = await self._upload_to_cloud(data)
            
            if success:
                self.sync_count += 1
                self.total_records_synced += len(data)
                self.consecutive_errors = 0
                self.last_sync_time = datetime.utcnow()
                self.last_sync_timestamp = datetime.fromisoformat(data[-1]['timestamp'])
                self.last_error = None
                
                logger.info(
                    f"✅ Synced {len(data)} records "
                    f"(Total: {self.total_records_synced}, "
                    f"Syncs: {self.sync_count})"
                )
            else:
                self.error_count += 1
                self.consecutive_errors += 1
                logger.warning(f"⚠️  Sync failed (Consecutive errors: {self.consecutive_errors})")
            
        except Exception as e:
            logger.error(f"Sync data error: {e}")
            self.error_count += 1
            self.consecutive_errors += 1
            self.last_error = str(e)
    
    def _get_unsynced_data(self) -> List[Dict]:
        """
        Get unsynced sensor readings from database.
        
        Returns:
            List of sensor reading dictionaries
        """
        db = SessionLocal()
        try:
            # Determine starting point
            if self.last_sync_timestamp:
                since = self.last_sync_timestamp
            else:
                # First sync: get last hour
                since = datetime.utcnow() - timedelta(hours=1)
            
            # Query unsynced readings
            readings = db.query(SensorReadingDB).filter(
                SensorReadingDB.timestamp > since
            ).order_by(
                SensorReadingDB.timestamp.asc()
            ).limit(self.batch_size).all()
            
            # Convert to dictionaries
            return [
                {
                    "device_id": r.device_id,
                    "timestamp": r.timestamp.isoformat(),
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
            
        except Exception as e:
            logger.error(f"Failed to get unsynced data: {e}")
            return []
        finally:
            db.close()
    
    async def _upload_to_cloud(self, data: List[Dict]) -> bool:
        """
        Upload data to cloud API.
        
        Args:
            data: List of sensor readings
        
        Returns:
            True if successful
        """
        if not data:
            return True
        
        url = f"{settings.CLOUD_API_URL}/api/v1/sensor/batch"
        
        headers = {
            "X-API-Key": settings.CLOUD_API_KEY,
            "Content-Type": "application/json"
        }
        
        payload = {
            "readings": data,
            "source": settings.DEVICE_ID,
            "sync_id": f"sync_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
        }
        
        # Retry logic
        for attempt in range(self.max_retries):
            try:
                # Use asyncio executor to avoid blocking
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: requests.post(
                        url,
                        headers=headers,
                        json=payload,
                        timeout=30
                    )
                )
                
                if response.status_code in [200, 201]:
                    logger.debug(f"Cloud API success: {response.status_code}")
                    return True
                else:
                    logger.error(
                        f"Cloud API error (attempt {attempt + 1}/{self.max_retries}): "
                        f"{response.status_code} - {response.text[:200]}"
                    )
                    
                    # Don't retry on client errors (4xx)
                    if 400 <= response.status_code < 500:
                        logger.error("Client error, not retrying")
                        return False
                
            except requests.exceptions.Timeout:
                logger.warning(f"Cloud API timeout (attempt {attempt + 1}/{self.max_retries})")
            except requests.exceptions.ConnectionError:
                logger.warning(f"Connection error (attempt {attempt + 1}/{self.max_retries})")
            except Exception as e:
                logger.error(f"Upload error (attempt {attempt + 1}/{self.max_retries}): {e}")
            
            # Wait before retry
            if attempt < self.max_retries - 1:
                await asyncio.sleep(5 * (attempt + 1))  # Exponential backoff
        
        return False
    
    async def force_sync(self) -> Dict:
        """
        Force immediate sync (bypass interval).
        
        Returns:
            Sync result dictionary
        """
        logger.info("Force cloud sync triggered")
        
        try:
            data = self._get_unsynced_data()
            
            if not data:
                return {
                    "status": "success",
                    "message": "No data to sync",
                    "records": 0
                }
            
            success = await self._upload_to_cloud(data)
            
            if success:
                self.sync_count += 1
                self.total_records_synced += len(data)
                self.last_sync_time = datetime.utcnow()
                
                return {
                    "status": "success",
                    "message": f"Synced {len(data)} records",
                    "records": len(data)
                }
            else:
                self.error_count += 1
                
                return {
                    "status": "error",
                    "message": "Sync failed",
                    "records": 0
                }
            
        except Exception as e:
            logger.error(f"Force sync error: {e}")
            return {
                "status": "error",
                "message": str(e),
                "records": 0
            }
    
    def get_status(self) -> Dict:
        """
        Get cloud sync status.
        
        Returns:
            Status dictionary with statistics
        """
        status = {
            "enabled": settings.CLOUD_SYNC_ENABLED,
            "running": self.running,
            "cloud_url": settings.CLOUD_API_URL if settings.CLOUD_SYNC_ENABLED else None,
            "sync_interval_seconds": self.sync_interval,
            "batch_size": self.batch_size,
            "statistics": {
                "sync_count": self.sync_count,
                "total_records_synced": self.total_records_synced,
                "error_count": self.error_count,
                "consecutive_errors": self.consecutive_errors,
                "last_sync": self.last_sync_time.isoformat() if self.last_sync_time else None,
                "last_error": self.last_error
            },
            "health": self._get_health_status()
        }
        
        # Calculate next sync time
        if self.last_sync_time:
            next_sync = self.last_sync_time + timedelta(seconds=self.sync_interval)
            status["next_sync"] = next_sync.isoformat()
            status["seconds_until_next_sync"] = max(0, (next_sync - datetime.utcnow()).total_seconds())
        
        return status
    
    def _get_health_status(self) -> str:
        """
        Determine health status.
        
        Returns:
            Health status: "healthy", "degraded", or "unhealthy"
        """
        if not settings.CLOUD_SYNC_ENABLED:
            return "disabled"
        
        if not self.running:
            return "stopped"
        
        if self.consecutive_errors >= 5:
            return "unhealthy"
        elif self.consecutive_errors >= 2:
            return "degraded"
        
        return "healthy"


# Global cloud sync task instance (alternative to cloud_sync_service)
cloud_sync_task = CloudSyncTask()