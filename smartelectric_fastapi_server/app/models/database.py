"""
SQLAlchemy Database Models

ORM models for TimescaleDB (PostgreSQL) tables.
"""

from sqlalchemy import (
    Column, Integer, String, Float, DateTime, Boolean, 
    JSON, Text, ForeignKey, Index, CheckConstraint
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime

Base = declarative_base()


# ============================================================================
# SENSOR DATA TABLES
# ============================================================================

class SensorReadingDB(Base):
    """
    Sensor readings from edge devices.
    
    TimescaleDB hypertable for efficient time-series queries.
    """
    __tablename__ = "sensor_readings"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_id = Column(String(100), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Power measurements
    load_kw = Column(Float, nullable=False)
    voltage = Column(Float, nullable=True)
    current = Column(Float, nullable=True)
    power_factor = Column(Float, nullable=True)
    frequency = Column(Float, nullable=True)
    
    # Environmental data
    temperature = Column(Float, nullable=True)
    humidity = Column(Float, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    
    __table_args__ = (
        Index('ix_sensor_device_time', 'device_id', 'timestamp'),
        CheckConstraint('load_kw >= 0', name='check_load_positive'),
        {'comment': 'TimescaleDB hypertable for sensor readings'}
    )
    
    def __repr__(self):
        return f"<SensorReading(device={self.device_id}, time={self.timestamp}, load={self.load_kw})>"


class ApplianceReadingDB(Base):
    """Individual appliance sensor readings"""
    __tablename__ = "appliance_readings"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    appliance_id = Column(String(100), nullable=False, index=True)
    appliance_type = Column(String(50), nullable=False)
    appliance_name = Column(String(200), nullable=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Measurements
    power_w = Column(Float, nullable=False)
    state = Column(String(20), nullable=False)  # on, off, standby
    duration_minutes = Column(Float, nullable=True)
    
    # Location
    location = Column(String(100), nullable=True)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    
    __table_args__ = (
        Index('ix_appliance_time', 'appliance_id', 'timestamp'),
        CheckConstraint('power_w >= 0', name='check_power_positive'),
        {'comment': 'Individual appliance measurements'}
    )
    
    def __repr__(self):
        return f"<ApplianceReading(id={self.appliance_id}, power={self.power_w}W, state={self.state})>"


# ============================================================================
# PREDICTION & ANALYSIS TABLES
# ============================================================================

class PredictionDB(Base):
    """Load predictions from Model-1"""
    __tablename__ = "predictions"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_id = Column(String(100), nullable=False, index=True)
    
    # Prediction metadata
    timestamp_predicted_for = Column(DateTime, nullable=False, index=True)
    prediction_horizon = Column(Integer, nullable=False)  # Number of timesteps
    
    # Predictions
    predicted_load = Column(Float, nullable=False)
    confidence_lower = Column(Float, nullable=True)
    confidence_upper = Column(Float, nullable=True)
    
    # Actual value (filled in later for accuracy tracking)
    actual_load = Column(Float, nullable=True)
    error = Column(Float, nullable=True)  # predicted - actual
    absolute_error = Column(Float, nullable=True)
    percentage_error = Column(Float, nullable=True)
    
    # Model info
    model_version = Column(String(20), nullable=False)
    inference_time_ms = Column(Float, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    
    __table_args__ = (
        Index('ix_prediction_device_time', 'device_id', 'timestamp_predicted_for'),
        {'comment': 'Load predictions from Model-1'}
    )
    
    def __repr__(self):
        return f"<Prediction(device={self.device_id}, pred={self.predicted_load}, for={self.timestamp_predicted_for})>"


class AnalysisDB(Base):
    """Consumption analysis from Model-2"""
    __tablename__ = "consumption_analysis"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_id = Column(String(100), nullable=False, index=True)
    timestamp = Column(DateTime, nullable=False, index=True)
    
    # Classification
    classification = Column(String(20), nullable=False)  # low, normal, high
    confidence = Column(Float, nullable=False)
    predicted_load_kw = Column(Float, nullable=False)
    current_load_kw = Column(Float, nullable=False)
    
    # Attributions (JSON)
    attributions = Column(JSON, nullable=True)
    
    # Explanation
    explanation = Column(Text, nullable=True)
    
    # Suggestions (JSON)
    suggestions = Column(JSON, nullable=True)
    total_potential_savings_kwh = Column(Float, nullable=True)
    total_potential_savings_cost = Column(Float, nullable=True)
    
    # Model info
    model_version = Column(String(20), nullable=False)
    inference_time_ms = Column(Float, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    
    __table_args__ = (
        Index('ix_analysis_device_time', 'device_id', 'timestamp'),
        Index('ix_analysis_classification', 'classification'),
        {'comment': 'Consumption analysis from Model-2'}
    )
    
    def __repr__(self):
        return f"<Analysis(device={self.device_id}, class={self.classification}, load={self.current_load_kw})>"


# ============================================================================
# APPLIANCE CONTROL TABLES
# ============================================================================

class ApplianceControlLogDB(Base):
    """Log of appliance control actions"""
    __tablename__ = "appliance_control_logs"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    appliance_id = Column(String(100), nullable=False, index=True)
    appliance_name = Column(String(200), nullable=True)
    
    # Control action
    action = Column(String(50), nullable=False)  # turn_on, turn_off, adjust_settings
    parameters = Column(JSON, nullable=True)
    
    # Execution
    requested_at = Column(DateTime, nullable=False)
    executed_at = Column(DateTime, nullable=True)
    success = Column(Boolean, nullable=False)
    message = Column(Text, nullable=True)
    
    # User/system info
    triggered_by = Column(String(100), nullable=True)  # user, system, automation
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    
    __table_args__ = (
        Index('ix_control_appliance_time', 'appliance_id', 'requested_at'),
        {'comment': 'Appliance control action logs'}
    )
    
    def __repr__(self):
        return f"<ControlLog(appliance={self.appliance_id}, action={self.action}, success={self.success})>"


# ============================================================================
# EDGE DEVICE MANAGEMENT TABLES
# ============================================================================

class EdgeDeviceDB(Base):
    """Edge devices (Jetson Nano, etc.)"""
    __tablename__ = "edge_devices"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_id = Column(String(100), unique=True, nullable=False, index=True)
    device_name = Column(String(200), nullable=True)
    device_type = Column(String(50), nullable=False)  # jetson_nano, raspberry_pi
    
    # Status
    status = Column(String(20), nullable=False, default='offline')  # online, offline, degraded
    health = Column(String(20), nullable=False, default='unknown')  # good, warning, critical
    
    # System info
    model_version = Column(String(20), nullable=True)
    firmware_version = Column(String(20), nullable=True)
    
    # Sync info
    last_heartbeat = Column(DateTime, nullable=True)
    last_sync = Column(DateTime, nullable=True)
    buffered_records = Column(Integer, default=0)
    
    # System health
    cpu_percent = Column(Float, nullable=True)
    memory_percent = Column(Float, nullable=True)
    disk_percent = Column(Float, nullable=True)
    temperature_celsius = Column(Float, nullable=True)
    
    # Location
    location = Column(String(200), nullable=True)
    
    # Configuration (JSON)
    config = Column(JSON, nullable=True)
    
    # Metadata
    registered_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<EdgeDevice(id={self.device_id}, status={self.status}, health={self.health})>"


# ============================================================================
# USER & AUTHENTICATION TABLES
# ============================================================================

class UserDB(Base):
    """User accounts"""
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    email = Column(String(100), unique=True, nullable=False, index=True)
    hashed_password = Column(String(200), nullable=False)
    full_name = Column(String(200), nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True, nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    
    # Preferences (JSON)
    preferences = Column(JSON, nullable=True)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    last_login = Column(DateTime, nullable=True)
    
    def __repr__(self):
        return f"<User(username={self.username}, email={self.email})>"


# ============================================================================
# ALERT TABLES
# ============================================================================

class AlertDB(Base):
    """System alerts"""
    __tablename__ = "alerts"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    alert_id = Column(String(100), unique=True, nullable=False, index=True)
    
    # Alert info
    severity = Column(String(20), nullable=False, index=True)  # info, warning, critical
    title = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    
    # Context
    device_id = Column(String(100), nullable=True, index=True)
    appliance_id = Column(String(100), nullable=True)
    load_kw = Column(Float, nullable=True)
    
    # Status
    acknowledged = Column(Boolean, default=False, nullable=False)
    acknowledged_at = Column(DateTime, nullable=True)
    acknowledged_by = Column(String(100), nullable=True)
    
    # Metadata
    created_at = Column(DateTime, server_default=func.now(), index=True)
    
    __table_args__ = (
        Index('ix_alert_severity_time', 'severity', 'created_at'),
        {'comment': 'System alerts and notifications'}
    )
    
    def __repr__(self):
        return f"<Alert(id={self.alert_id}, severity={self.severity}, ack={self.acknowledged})>"


# ============================================================================
# AUDIT LOG TABLE
# ============================================================================

class AuditLogDB(Base):
    """Audit log for all system actions"""
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    timestamp = Column(DateTime, server_default=func.now(), nullable=False, index=True)
    
    # Action info
    action_type = Column(String(50), nullable=False, index=True)
    action_details = Column(JSON, nullable=True)
    
    # User/system
    user_id = Column(Integer, nullable=True)
    username = Column(String(50), nullable=True)
    source = Column(String(50), nullable=True)  # api, system, edge_device
    
    # Request info
    ip_address = Column(String(50), nullable=True)
    user_agent = Column(String(200), nullable=True)
    
    # Result
    success = Column(Boolean, nullable=False)
    error_message = Column(Text, nullable=True)
    
    __table_args__ = (
        Index('ix_audit_action_time', 'action_type', 'timestamp'),
        {'comment': 'Audit trail for all system actions'}
    )
    
    def __repr__(self):
        return f"<AuditLog(action={self.action_type}, user={self.username}, time={self.timestamp})>"