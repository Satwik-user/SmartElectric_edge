"""
SmartElectric Models Package

Contains:
- Pydantic schemas for request/response validation
- SQLAlchemy ORM models for database tables
"""

from app.models.schemas import (
    # Enums
    LoadClassification,
    ApplianceType,
    
    # Model-1 (Forecaster) Schemas
    LoadPredictionRequest,
    LoadPredictionResponse,
    
    # Model-2 (Decision) Schemas
    ApplianceReading,
    ConsumptionAnalysisRequest,
    ApplianceAttribution,
    OptimizationSuggestion,
    ConsumptionAnalysisResponse,
    
    # Sensor Schemas
    SensorReading,
    BatchSensorData,
    
    # Dashboard Schemas
    DashboardSummary
)

from app.models.database import (
    Base,
    SensorReadingDB,
    ApplianceReadingDB,
    PredictionDB,
    AnalysisDB,
    ApplianceControlLogDB,
    EdgeDeviceDB,
    UserDB
)

__all__ = [
    # Enums
    "LoadClassification",
    "ApplianceType",
    
    # Schemas
    "LoadPredictionRequest",
    "LoadPredictionResponse",
    "ApplianceReading",
    "ConsumptionAnalysisRequest",
    "ApplianceAttribution",
    "OptimizationSuggestion",
    "ConsumptionAnalysisResponse",
    "SensorReading",
    "BatchSensorData",
    "DashboardSummary",
    
    # Database Models
    "Base",
    "SensorReadingDB",
    "ApplianceReadingDB",
    "PredictionDB",
    "AnalysisDB",
    "ApplianceControlLogDB",
    "EdgeDeviceDB",
    "UserDB"
]