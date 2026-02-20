"""
SmartElectric Background Tasks Package

Background tasks for Jetson Nano edge server:
- Sensor Reader: Continuous sensor data collection
- Cloud Sync: Periodic data synchronization to cloud server

These tasks run in the background using asyncio.
"""

from app.tasks.sensor_reader import SensorReader, sensor_reader
from app.tasks.cloud_sync import CloudSyncTask

__all__ = [
    "SensorReader",
    "sensor_reader",
    "CloudSyncTask"
]