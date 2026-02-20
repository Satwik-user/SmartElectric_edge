"""
Cloud Sync Service

Periodically sync buffered data from Jetson Nano to cloud server.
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
from app.services.database_service import DatabaseService

logger = logging.getLogger(__name__)


class CloudSyncService:
    """
    Background service to sync data from edge to cloud.
    
    Features:
    - Buffers data locally in SQLite
    - Syncs to cloud API periodically
    - Handles connection failures gracefully
    - Retries failed uploads
    - Tracks sync status
    """
    
    def __init__(self):
        self.running = False
        self.task = None
        self.last_sync = None
        self.last_sync_timestamp = None
        self.sync_errors = 0
        self.total_synced = 0
        
        logger.info("CloudSyncService initialized")
    
    async def start(self):
        """Start sync loop"""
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
            f"Interval: {settings.CLOUD_SYNC_INTERVAL}s)"
        )
    
    async def stop(self):
        """Stop sync loop"""
        self.running = False
        if self.task:
            self.task.cancel()
            try:
                await self.task
            except asyncio.CancelledError:
                pass
        logger.info("Cloud sync stopped")
    
    async def _sync_loop(self):
        """Main sync loop"""
        # Wait a bit before first sync
        await asyncio.sleep(30)
        
        while self.running:
            try:
                # Get unsync'd data
                data = self._get_unsynced_data()
                
                if data:
                    logger.info(f"Syncing {len(data)} readings to cloud...")
                    success = await self._upload_to_cloud(data)
                    
                    if success:
                        self.last_sync = datetime.utcnow()
                        self.last_sync_timestamp = data[-1]['timestamp'] if data else None
                        self.total_synced += len(data)
                        self.sync_errors = 0
                        logger.info(f"✅ Synced {len(data)} readings (Total: {self.total_synced})")
                    else:
                        self.sync_errors += 1
                        logger.warning(f"⚠️  Sync failed (Errors: {self.sync_errors})")
                else:
                    logger.debug("No new data to sync")
                
                # Wait for next sync
                await asyncio.sleep(settings.CLOUD_SYNC_INTERVAL)
                
            except Exception as e:
                logger.error(f"Sync loop error: {e}")
                self.sync_errors += 1
                await asyncio.sleep(60)  # Wait before retry
    
    def _get_unsynced_data(self, limit: int = 1000) -> List[Dict]:
        """
        Get unsynced sensor readings from database.
        
        Args:
            limit: Maximum records to sync at once
        
        Returns:
            List of sensor reading dictionaries
        """
        db = SessionLocal()
        try:
            # Get readings since last sync (or last hour if first sync)
            if self.last_sync_timestamp:
                since = datetime.fromisoformat(self.last_sync_timestamp)
            else:
                since = datetime.utcnow() - timedelta(hours=1)
            
            readings = db.query(SensorReadingDB).filter(
                SensorReadingDB.timestamp > since
            ).order_by(SensorReadingDB.timestamp.asc()).limit(limit).all()
            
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
            True if successful, False otherwise
        """
        if not data:
            return True
        
        try:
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
            
            # Use asyncio to avoid blocking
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
            
            if response.status_code == 201:
                logger.debug(f"Cloud API response: {response.json()}")
                return True
            else:
                logger.error(
                    f"Cloud API error: {response.status_code} - {response.text}"
                )
                return False
                
        except requests.exceptions.Timeout:
            logger.error("Cloud API timeout")
            return False
        except requests.exceptions.ConnectionError:
            logger.error("Failed to connect to cloud API")
            return False
        except Exception as e:
            logger.error(f"Upload failed: {e}")
            return False
    
    def get_status(self) -> Dict:
        """
        Get sync status.
        
        Returns:
            Dictionary with sync status information
        """
        status = {
            "enabled": settings.CLOUD_SYNC_ENABLED,
            "running": self.running,
            "cloud_url": settings.CLOUD_API_URL if settings.CLOUD_SYNC_ENABLED else None,
            "last_sync": self.last_sync.isoformat() if self.last_sync else None,
            "sync_interval_seconds": settings.CLOUD_SYNC_INTERVAL,
            "total_synced": self.total_synced,
            "sync_errors": self.sync_errors,
            "health": "healthy" if self.sync_errors < 3 else "degraded"
        }
        
        # Calculate next sync time
        if self.last_sync:
            next_sync = self.last_sync + timedelta(seconds=settings.CLOUD_SYNC_INTERVAL)
            status["next_sync"] = next_sync.isoformat()
            status["seconds_until_next_sync"] = (next_sync - datetime.utcnow()).total_seconds()
        
        return status
    
    async def force_sync(self) -> Dict:
        """
        Force immediate sync (manual trigger).
        
        Returns:
            Sync result
        """
        logger.info("Force sync triggered")
        
        data = self._get_unsynced_data()
        
        if not data:
            return {
                "status": "success",
                "message": "No data to sync",
                "records": 0
            }
        
        success = await self._upload_to_cloud(data)
        
        if success:
            self.last_sync = datetime.utcnow()
            self.total_synced += len(data)
            return {
                "status": "success",
                "message": f"Synced {len(data)} records",
                "records": len(data)
            }
        else:
            self.sync_errors += 1
            return {
                "status": "error",
                "message": "Sync failed",
                "records": 0
            }


# Global instance
cloud_sync_service = CloudSyncService()