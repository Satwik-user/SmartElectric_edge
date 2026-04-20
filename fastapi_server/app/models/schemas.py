"""
Pydantic Request/Response Schemas

Defines all API request and response models for type safety,
validation, and automatic OpenAPI documentation.
"""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

# ============================================================
# SENSOR SCHEMAS
# ============================================================


class SensorReadingResponse(BaseModel):
    """Response model for a single sensor reading."""

    id: int
    timestamp: datetime
    voltage: Optional[float] = None
    total_current: Optional[float] = None
    total_power: Optional[float] = None
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    motion_detected: Optional[int] = 0

    class Config:
        from_attributes = True


class SensorHistoryParams(BaseModel):
    """Query parameters for sensor history."""

    hours: int = Field(default=24, ge=1, le=720, description="Hours of history")
    limit: int = Field(default=100, ge=1, le=10000, description="Max records")


class SensorStatisticsResponse(BaseModel):
    """Statistics for sensor readings."""

    period: str
    avg_power: float
    max_power: float
    min_power: float
    avg_temperature: Optional[float] = None
    avg_humidity: Optional[float] = None
    total_readings: int
    total_energy_kwh: float
    estimated_cost: float


# ============================================================
# APPLIANCE SCHEMAS
# ============================================================


class ApplianceState(BaseModel):
    """Current state of a single appliance."""

    name: str
    current: Optional[float] = 0.0
    power: Optional[float] = 0.0
    state: int = Field(description="0=OFF, 1=ON")
    state_label: str = ""
    last_updated: Optional[datetime] = None

    class Config:
        from_attributes = True


class AllAppliancesResponse(BaseModel):
    """Current state of all appliances."""

    appliances: Dict[str, ApplianceState]
    total_power: float
    timestamp: Optional[datetime] = None


class ApplianceReadingResponse(BaseModel):
    """Response model for an appliance reading."""

    id: int
    timestamp: datetime
    appliance_name: str
    current: Optional[float] = None
    power: Optional[float] = None
    state: Optional[int] = 0

    class Config:
        from_attributes = True


class ApplianceStatisticsResponse(BaseModel):
    """Statistics for a specific appliance."""

    appliance_name: str
    period: str
    avg_power: float
    max_power: float
    min_power: float
    total_energy_kwh: float
    estimated_cost: float
    on_time_hours: float
    off_time_hours: float
    total_readings: int


# ============================================================
# RELAY CONTROL SCHEMAS
# ============================================================


class RelayControlRequest(BaseModel):
    """Request body for relay control."""

    state: bool = Field(description="true=ON, false=OFF")


class RelayControlAllRequest(BaseModel):
    """Request body for controlling all relays."""

    state: bool = Field(description="true=ON all, false=OFF all")


class RelayControlResponse(BaseModel):
    """Response after relay control command."""

    success: bool
    relay_name: str
    requested_state: str  # "ON" or "OFF"
    message: str
    mqtt_published: bool
    timestamp: datetime


class RelayStatusResponse(BaseModel):
    """Current status of all relays."""

    relays: Dict[str, bool]
    last_updated: Optional[datetime] = None


class RelayEventResponse(BaseModel):
    """Response model for a relay event."""

    id: int
    timestamp: datetime
    relay_name: str
    state: int
    state_label: str
    source: str

    class Config:
        from_attributes = True


# ============================================================
# DASHBOARD SCHEMAS
# ============================================================


class DashboardStatsResponse(BaseModel):
    """Aggregated dashboard statistics."""

    # Current readings
    current_power: float = 0.0
    current_voltage: float = 0.0
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    motion_detected: bool = False

    # Relay states
    relay_states: Dict[str, bool] = {}

    # Appliance breakdown
    appliances: Dict[str, ApplianceState] = {}

    # Device status
    device_online: bool = False
    device_ip: Optional[str] = None
    device_uptime: Optional[int] = None

    # Summary stats
    today_energy_kwh: float = 0.0
    today_cost: float = 0.0
    last_update: Optional[datetime] = None


class RealtimeResponse(BaseModel):
    """Real-time update response."""

    power: float
    voltage: float
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    appliances: Dict[str, float] = {}
    timestamp: datetime


# ============================================================
# ANALYTICS SCHEMAS
# ============================================================


class PowerStatisticsResponse(BaseModel):
    """Power consumption analytics."""

    period: str
    total_energy_kwh: float
    avg_power_w: float
    peak_power_w: float
    min_power_w: float
    estimated_cost_inr: float
    readings_count: int


class CostEstimationResponse(BaseModel):
    """Energy cost estimation."""

    period: str
    total_energy_kwh: float
    tariff_rate: float
    estimated_cost: float
    per_appliance: Dict[str, float] = {}
    currency: str = "INR"


class PeakHoursResponse(BaseModel):
    """Peak usage hours analysis."""

    peak_hours: List[Dict]
    avg_peak_power: float
    avg_offpeak_power: float


# ============================================================
# HEALTH & ADMIN SCHEMAS
# ============================================================


class HealthResponse(BaseModel):
    """System health check response."""

    status: str
    service: str
    version: str
    database: str
    mqtt: str
    device: str
    uptime_seconds: Optional[int] = None
    timestamp: datetime


class SystemInfoResponse(BaseModel):
    """System information."""

    app_name: str
    version: str
    environment: str
    database_path: str
    mqtt_broker: str
    tariff_rate: float
    appliances: List[str]
