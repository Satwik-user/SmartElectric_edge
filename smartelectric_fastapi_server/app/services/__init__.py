"""
SmartElectric Services Package - Jetson Edge

Business logic layer for Jetson Nano edge server:
- ML model inference (optional)
- Data preprocessing
- Database operations (SQLite)
- Cloud synchronization (optional)
"""

from app.services.forecaster_service import ForecasterService
from app.services.preprocessing_service import PreprocessingService
from app.services.database_service import DatabaseService
from app.services.cloud_sync_service import CloudSyncService

# Optional services
try:
    from app.services.decision_service import DecisionService
except ImportError:
    DecisionService = None

__all__ = [
    "ForecasterService",
    "DecisionService",
    "PreprocessingService",
    "DatabaseService",
    "CloudSyncService"
]