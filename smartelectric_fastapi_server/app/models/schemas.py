"""
Pydantic Schemas for Request/Response Validation

All API request and response models using Pydantic for:
- Automatic validation
- JSON serialization
- API documentation
- Type safety
"""

from pydantic import BaseModel, Field, validator, root_validator
from datetime import datetime
from typing import List, Optional, Dict, Any
from enum import Enum


# ============================================================================
# ENUMS
# ============================================================================

class LoadClassification(str, Enum):
    """Load classification categories"""
    LOW = "low"
    NORMAL = "normal"
    HIGH = "high"


class ApplianceType(str, Enum):
    """Supported appliance types"""
    AC = "air_conditioner"
    GEYSER = "water_heater"
    REFRIGERATOR = "refrigerator"
    WASHING_MACHINE = "washing_machine"
    FAN = "fan"
    TV = "television"
    MOTOR_PUMP = "motor_pump"
    MICROWAVE = "microwave"
    ELECTRIC_STOVE = "electric_stove"
    DISHWASHER = "dishwasher"
    OTHER = "other"


class ApplianceState(str, Enum):
    """Appliance operational states"""
    ON = "on"
    OFF = "off"
    STANDBY = "standby"
    IDLE = "idle"


class AlertSeverity(str, Enum):
    """Alert severity levels"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


# ============================================================================
# BASE SCHEMAS
# ============================================================================

class TimestampMixin(BaseModel):
    """Mixin for timestamp fields"""
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat()
        }


# ============================================================================
# MODEL-1 (LOAD FORECASTER) SCHEMAS
# ============================================================================

class LoadPredictionRequest(BaseModel):
    """
    Request schema for load prediction from Model-1.
    
    Requires 96 timesteps of historical data (24 hours @ 15-min intervals)
    with 16 features per timestep.
    """
    historical_data: List[List[float]] = Field(
        ...,
        description="Historical sensor data. Shape: (96, 16)",
        min_items=96,
        max_items=96
    )
    timestamps: List[datetime] = Field(
        ...,
        description="Corresponding timestamps for historical data",
        min_items=96,
        max_items=96
    )
    device_id: Optional[str] = Field(
        default="default",
        description="Device identifier"
    )
    
    @validator("historical_data")
    def validate_features(cls, v):
        """Validate each timestep has 16 features"""
        for i, timestep in enumerate(v):
            if len(timestep) != 16:
                raise ValueError(
                    f"Timestep {i} must have 16 features, got {len(timestep)}"
                )
        return v
    
    @validator("timestamps")
    def validate_timestamps(cls, v):
        """Ensure timestamps are in chronological order"""
        for i in range(1, len(v)):
            if v[i] <= v[i-1]:
                raise ValueError(
                    f"Timestamps must be in chronological order. "
                    f"Error at index {i}"
                )
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "historical_data": [[1.5, 230.0, 6.5, 1.2, 0.3, 0.4, 0.5, 0.7, 0.7, 0.0, 1.0, 0.0, 1.45, 0.15, 1.48, 1.52] for _ in range(96)],
                "timestamps": ["2026-02-13T00:00:00Z" for _ in range(96)],
                "device_id": "jetson_nano_001"
            }
        }


class LoadPredictionResponse(TimestampMixin):
    """Response schema for load prediction"""
    predicted_load: List[float] = Field(
        ...,
        description="Predicted load for next 4 timesteps (kW)"
    )
    confidence_lower: List[float] = Field(
        ...,
        description="Lower bound of 95% confidence interval"
    )
    confidence_upper: List[float] = Field(
        ...,
        description="Upper bound of 95% confidence interval"
    )
    timestamps: List[datetime] = Field(
        ...,
        description="Future timestamps for predictions"
    )
    model_version: str = Field(default="1.0.0")
    inference_time_ms: float = Field(
        ...,
        description="Inference time in milliseconds"
    )
    device_id: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "predicted_load": [1.234, 1.456, 1.678, 1.890],
                "confidence_lower": [1.100, 1.300, 1.500, 1.700],
                "confidence_upper": [1.350, 1.600, 1.850, 2.050],
                "timestamps": ["2026-02-13T12:15:00Z", "2026-02-13T12:30:00Z", "2026-02-13T12:45:00Z", "2026-02-13T13:00:00Z"],
                "model_version": "1.0.0",
                "inference_time_ms": 45.2,
                "timestamp": "2026-02-13T12:00:00Z"
            }
        }


# ============================================================================
# MODEL-2 (DECISION MODEL) SCHEMAS
# ============================================================================

class ApplianceReading(BaseModel):
    """Individual appliance sensor reading"""
    appliance_id: str = Field(..., description="Unique appliance identifier")
    appliance_type: ApplianceType = Field(..., description="Type of appliance")
    appliance_name: Optional[str] = Field(None, description="Human-readable name")
    power_w: float = Field(..., ge=0, description="Current power consumption in watts")
    state: ApplianceState = Field(..., description="Current state")
    duration_minutes: Optional[float] = Field(
        None,
        ge=0,
        description="Duration in current state (minutes)"
    )
    location: Optional[str] = Field(None, description="Physical location")
    
    class Config:
        schema_extra = {
            "example": {
                "appliance_id": "ac_bedroom_001",
                "appliance_type": "air_conditioner",
                "appliance_name": "Bedroom AC",
                "power_w": 1500.0,
                "state": "on",
                "duration_minutes": 120.5,
                "location": "Bedroom 1"
            }
        }


class ConsumptionAnalysisRequest(BaseModel):
    """Request schema for consumption analysis from Model-2"""
    historical_load: List[float] = Field(
        ...,
        min_items=96,
        max_items=96,
        description="Historical load values (96 timesteps, kW)"
    )
    predicted_load: float = Field(
        ...,
        ge=0,
        description="Predicted load from Model-1 (kW)"
    )
    appliance_readings: List[ApplianceReading] = Field(
        ...,
        description="Current readings from all appliances"
    )
    timestamp: datetime = Field(
        default_factory=datetime.utcnow,
        description="Analysis timestamp"
    )
    user_preferences: Optional[Dict[str, Any]] = Field(
        default=None,
        description="User preferences for optimization"
    )
    
    @validator("appliance_readings")
    def validate_appliances(cls, v):
        """Ensure at least one appliance reading"""
        if len(v) == 0:
            raise ValueError("At least one appliance reading is required")
        return v
    
    class Config:
        schema_extra = {
            "example": {
                "historical_load": [1.5 for _ in range(96)],
                "predicted_load": 2.3,
                "appliance_readings": [
                    {
                        "appliance_id": "ac_bedroom",
                        "appliance_type": "air_conditioner",
                        "power_w": 1500,
                        "state": "on",
                        "duration_minutes": 120
                    }
                ],
                "timestamp": "2026-02-13T12:00:00Z"
            }
        }


class ApplianceAttribution(BaseModel):
    """Attribution of load to specific appliance"""
    appliance_id: str
    appliance_name: str
    appliance_type: ApplianceType
    contribution_kw: float = Field(..., ge=0)
    contribution_percentage: float = Field(..., ge=0, le=100)
    state: ApplianceState
    recommendation: Optional[str] = None
    
    class Config:
        schema_extra = {
            "example": {
                "appliance_id": "ac_bedroom",
                "appliance_name": "Bedroom AC",
                "appliance_type": "air_conditioner",
                "contribution_kw": 1.5,
                "contribution_percentage": 35.0,
                "state": "on",
                "recommendation": "Consider reducing temperature by 2°C"
            }
        }


class OptimizationSuggestion(BaseModel):
    """Energy optimization suggestion"""
    suggestion_id: str = Field(..., description="Unique suggestion ID")
    appliance_id: str
    appliance_name: str
    action: str = Field(
        ...,
        description="Suggested action: delay|reduce_duration|shift_time|turn_off|adjust_settings"
    )
    reason: str = Field(..., description="Why this suggestion is made")
    potential_savings_kwh: float = Field(..., ge=0)
    potential_savings_cost: float = Field(..., ge=0)
    potential_savings_percentage: Optional[float] = Field(None, ge=0, le=100)
    priority: int = Field(..., ge=1, le=3, description="1=high, 2=medium, 3=low")
    implementation_difficulty: Optional[str] = Field(
        None,
        description="easy|moderate|difficult"
    )
    user_impact: Optional[str] = Field(
        None,
        description="low|medium|high"
    )
    
    class Config:
        schema_extra = {
            "example": {
                "suggestion_id": "opt_001_20260213",
                "appliance_id": "ac_bedroom",
                "appliance_name": "Bedroom AC",
                "action": "adjust_settings",
                "reason": "Current temperature setting is 2°C lower than necessary for comfort",
                "potential_savings_kwh": 0.5,
                "potential_savings_cost": 0.06,
                "potential_savings_percentage": 15.0,
                "priority": 1,
                "implementation_difficulty": "easy",
                "user_impact": "low"
            }
        }


class ConsumptionAnalysisResponse(TimestampMixin):
    """Response schema for consumption analysis"""
    classification: LoadClassification
    confidence: float = Field(..., ge=0.0, le=1.0)
    predicted_load_kw: float
    current_load_kw: float
    attributions: List[ApplianceAttribution]
    explanation: str = Field(..., description="Human-readable explanation")
    suggestions: List[OptimizationSuggestion]
    total_potential_savings_kwh: Optional[float] = None
    total_potential_savings_cost: Optional[float] = None
    model_version: str = "1.0.0"
    inference_time_ms: float
    
    @root_validator
    def calculate_totals(cls, values):
        """Calculate total potential savings"""
        suggestions = values.get("suggestions", [])
        if suggestions:
            values["total_potential_savings_kwh"] = sum(
                s.potential_savings_kwh for s in suggestions
            )
            values["total_potential_savings_cost"] = sum(
                s.potential_savings_cost for s in suggestions
            )
        return values
    
    class Config:
        schema_extra = {
            "example": {
                "classification": "high",
                "confidence": 0.92,
                "predicted_load_kw": 2.3,
                "current_load_kw": 2.1,
                "attributions": [
                    {
                        "appliance_id": "ac_bedroom",
                        "appliance_name": "Bedroom AC",
                        "appliance_type": "air_conditioner",
                        "contribution_kw": 1.5,
                        "contribution_percentage": 71.4,
                        "state": "on"
                    }
                ],
                "explanation": "Load is classified as HIGH (2.1 kW). Main contributor: Bedroom AC (71.4%). Consider optimization.",
                "suggestions": [
                    {
                        "suggestion_id": "opt_001",
                        "appliance_id": "ac_bedroom",
                        "appliance_name": "Bedroom AC",
                        "action": "adjust_settings",
                        "reason": "Temperature can be increased by 2°C",
                        "potential_savings_kwh": 0.5,
                        "potential_savings_cost": 0.06,
                        "priority": 1
                    }
                ],
                "total_potential_savings_kwh": 0.5,
                "total_potential_savings_cost": 0.06,
                "model_version": "1.0.0",
                "inference_time_ms": 78.5,
                "timestamp": "2026-02-13T12:00:00Z"
            }
        }


# ============================================================================
# SENSOR DATA SCHEMAS
# ============================================================================

class SensorReading(TimestampMixin):
    """Single sensor reading from edge device"""
    device_id: str = Field(..., description="Edge device identifier")
    load_kw: float = Field(..., ge=0, description="Total load in kilowatts")
    voltage: Optional[float] = Field(None, ge=0, le=500, description="Voltage (V)")
    current: Optional[float] = Field(None, ge=0, description="Current (A)")
    power_factor: Optional[float] = Field(None, ge=0, le=1, description="Power factor")
    frequency: Optional[float] = Field(None, ge=45, le=65, description="Frequency (Hz)")
    temperature: Optional[float] = Field(None, ge=-50, le=100, description="Ambient temperature (°C)")
    humidity: Optional[float] = Field(None, ge=0, le=100, description="Humidity (%)")
    
    class Config:
        schema_extra = {
            "example": {
                "device_id": "jetson_nano_001",
                "timestamp": "2026-02-13T12:00:00Z",
                "load_kw": 2.34,
                "voltage": 230.5,
                "current": 10.15,
                "power_factor": 0.95,
                "frequency": 50.0,
                "temperature": 28.5,
                "humidity": 65.0
            }
        }


class BatchSensorData(BaseModel):
    """Batch of sensor readings for bulk ingestion"""
    readings: List[SensorReading] = Field(
        ...,
        min_items=1,
        max_items=5000,
        description="List of sensor readings"
    )
    source: str = Field(default="jetson_nano", description="Data source")
    sync_id: Optional[str] = Field(None, description="Sync batch identifier")
    
    class Config:
        schema_extra = {
            "example": {
                "readings": [
                    {
                        "device_id": "jetson_nano_001",
                        "timestamp": "2026-02-13T12:00:00Z",
                        "load_kw": 2.34,
                        "voltage": 230.5
                    }
                ],
                "source": "jetson_nano",
                "sync_id": "sync_20260213_120000"
            }
        }


# ============================================================================
# DASHBOARD SCHEMAS
# ============================================================================

class TopConsumer(BaseModel):
    """Top energy consumer information"""
    appliance: str
    appliance_type: Optional[ApplianceType] = None
    power_kw: float = Field(..., ge=0)
    percentage: float = Field(..., ge=0, le=100)


class DashboardSummary(TimestampMixin):
    """Comprehensive dashboard summary"""
    current_load_kw: float = Field(..., ge=0)
    predicted_next_hour: float = Field(..., ge=0)
    classification: LoadClassification
    today_consumption_kwh: float = Field(..., ge=0)
    today_cost: float = Field(..., ge=0)
    yesterday_consumption_kwh: Optional[float] = None
    consumption_change_percentage: Optional[float] = None
    top_consumers: List[TopConsumer]
    active_suggestions: int = Field(..., ge=0)
    peak_load_today_kw: Optional[float] = None
    peak_load_time: Optional[datetime] = None
    
    class Config:
        schema_extra = {
            "example": {
                "current_load_kw": 2.34,
                "predicted_next_hour": 2.45,
                "classification": "normal",
                "today_consumption_kwh": 45.6,
                "today_cost": 5.47,
                "yesterday_consumption_kwh": 48.2,
                "consumption_change_percentage": -5.4,
                "top_consumers": [
                    {"appliance": "Air Conditioner", "power_kw": 1.5, "percentage": 35},
                    {"appliance": "Water Heater", "power_kw": 1.2, "percentage": 28}
                ],
                "active_suggestions": 3,
                "peak_load_today_kw": 3.2,
                "peak_load_time": "2026-02-13T14:30:00Z",
                "timestamp": "2026-02-13T12:00:00Z"
            }
        }


# ============================================================================
# ALERT SCHEMAS
# ============================================================================

class Alert(TimestampMixin):
    """System alert"""
    alert_id: str
    severity: AlertSeverity
    title: str
    message: str
    device_id: Optional[str] = None
    appliance_id: Optional[str] = None
    load_kw: Optional[float] = None
    acknowledged: bool = False
    acknowledged_at: Optional[datetime] = None
    
    class Config:
        schema_extra = {
            "example": {
                "alert_id": "alert_001",
                "severity": "warning",
                "title": "High Load Detected",
                "message": "Current load (3.2 kW) exceeds normal threshold",
                "device_id": "jetson_nano_001",
                "load_kw": 3.2,
                "acknowledged": False,
                "timestamp": "2026-02-13T12:00:00Z"
            }
        }


# ============================================================================
# USER & AUTH SCHEMAS
# ============================================================================

class UserCreate(BaseModel):
    """User creation schema"""
    username: str = Field(..., min_length=3, max_length=50)
    email: str = Field(..., regex=r"^[\w\.-]+@[\w\.-]+\.\w+$")
    password: str = Field(..., min_length=8)
    full_name: Optional[str] = None


class UserResponse(BaseModel):
    """User response schema"""
    user_id: int
    username: str
    email: str
    full_name: Optional[str]
    created_at: datetime
    is_active: bool
    
    class Config:
        orm_mode = True


class Token(BaseModel):
    """JWT token response"""
    access_token: str
    token_type: str = "bearer"
    expires_in: int


# ============================================================================
# EDGE DEVICE SCHEMAS
# ============================================================================

class EdgeDeviceStatus(BaseModel):
    """Edge device status report"""
    device_id: str
    status: str = Field(..., description="online|offline|degraded")
    health: str = Field(..., description="good|warning|critical")
    cpu_percent: Optional[float] = Field(None, ge=0, le=100)
    memory_percent: Optional[float] = Field(None, ge=0, le=100)
    disk_percent: Optional[float] = Field(None, ge=0, le=100)
    temperature_celsius: Optional[float] = None
    buffered_records: int = Field(default=0, ge=0)
    model_version: str
    last_sync: Optional[datetime] = None
    uptime_hours: Optional[float] = None
    
    class Config:
        schema_extra = {
            "example": {
                "device_id": "jetson_nano_001",
                "status": "online",
                "health": "good",
                "cpu_percent": 45.2,
                "memory_percent": 62.8,
                "disk_percent": 35.1,
                "temperature_celsius": 52.5,
                "buffered_records": 0,
                "model_version": "1.0.0",
                "last_sync": "2026-02-13T11:45:00Z",
                "uptime_hours": 72.5
            }
        }