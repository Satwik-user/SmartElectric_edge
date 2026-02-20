"""
Configuration Management for Jetson Nano Edge Server

Optimized settings for edge deployment with hardware integration.
"""

from pydantic_settings import BaseSettings
from pydantic import Field, validator
from typing import List, Optional
from pathlib import Path
import os
from datetime import datetime


class Settings(BaseSettings):
    """
    Application settings for Jetson Nano edge server.
    
    All settings can be overridden via environment variables.
    Create a .env file in the project root.
    """
    
    # ========== Device Identity ==========
    DEVICE_ID: str = Field(
        default="jetson_nano_001",
        description="Unique device identifier"
    )
    DEVICE_NAME: str = Field(
        default="Jetson Nano - Main Hub",
        description="Human-readable device name"
    )
    LOCATION: Optional[str] = Field(
        default=None,
        description="Physical location of device"
    )
    
    # ========== API Configuration ==========
    API_TITLE: str = "SmartElectric Edge API"
    API_DESCRIPTION: str = "Edge API running on Jetson Nano for local energy management"
    API_VERSION: str = "1.0.0-jetson"
    PORT: int = Field(default=5000, description="Server port (default: 5000)")
    DEBUG: bool = Field(default=False, description="Debug mode")
    ENVIRONMENT: str = Field(default="edge", description="Environment: edge|production")
    
    # ========== Security ==========
    API_KEY: str = Field(
        default="jetson_default_key_change_this",
        description="API key for authentication"
    )
    JWT_SECRET: str = Field(
        default="jetson_jwt_secret_change_this_min_32_chars",
        description="JWT secret key"
    )
    JWT_ALGORITHM: str = Field(default="HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60)
    
    # ========== CORS Configuration ==========
    CORS_ORIGINS: List[str] = Field(
        default=["*"],
        description="Allowed CORS origins (use '*' for local network)"
    )
    ALLOWED_HOSTS: List[str] = Field(default=["*"])
    
    @validator("CORS_ORIGINS", pre=True)
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",")]
        return v
    
    # ========== Database - SQLite Only ==========
    DATABASE_URL: str = Field(
        default="sqlite:///./data/smartelectric_edge.db",
        description="SQLite database URL"
    )
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    
    # ========== Redis - Optional (disabled by default) ==========
    REDIS_ENABLED: bool = Field(
        default=False,
        description="Enable Redis caching (not recommended for Jetson)"
    )
    REDIS_URL: str = Field(default="redis://localhost:6379/0")
    REDIS_CACHE_TTL: int = 300
    
    # ========== MQTT Configuration ==========
    MQTT_ENABLED: bool = Field(default=False, description="Enable MQTT client")
    MQTT_MODE: str = Field(
        default="client",
        description="MQTT mode: client (connect to broker) or disabled"
    )
    MQTT_BROKER: str = Field(
        default="localhost",
        description="MQTT broker address"
    )
    MQTT_PORT: int = Field(default=1883)
    MQTT_USERNAME: Optional[str] = None
    MQTT_PASSWORD: Optional[str] = None
    MQTT_TOPIC_SENSORS: str = Field(
        default="smartelectric/edge/sensors",
        description="MQTT topic for sensor data"
    )
    MQTT_TOPIC_CONTROL: str = Field(
        default="smartelectric/edge/control",
        description="MQTT topic for control commands"
    )
    MQTT_QOS: int = Field(default=1, description="MQTT QoS level (0, 1, or 2)")
    
    # ========== Cloud Sync - Optional ==========
    CLOUD_SYNC_ENABLED: bool = Field(
        default=False,
        description="Enable periodic cloud sync"
    )
    CLOUD_API_URL: Optional[str] = Field(
        default=None,
        description="Cloud API URL (e.g., https://your-server.com)"
    )
    CLOUD_API_KEY: Optional[str] = Field(
        default=None,
        description="Cloud API authentication key"
    )
    CLOUD_SYNC_INTERVAL: int = Field(
        default=900,
        description="Cloud sync interval in seconds (default: 15 min)"
    )
    
    # ========== Model Paths ==========
    MODELS_DIR: Path = Field(
        default=Path("./models"),
        description="Directory containing ML models"
    )
    MODEL1_PATH: Optional[Path] = None
    MODEL2_PATH: Optional[Path] = None
    SCALER_PATH: Optional[Path] = None
    CONFIG_PATH: Optional[Path] = None
    
    USE_LIGHTWEIGHT_MODELS: bool = Field(
        default=True,
        description="Use lightweight ONNX models optimized for edge"
    )
    INFERENCE_DEVICE: str = Field(
        default="cpu",
        description="Inference device: cpu or cuda"
    )
    
    @validator("MODEL1_PATH", "MODEL2_PATH", "SCALER_PATH", "CONFIG_PATH", pre=True, always=True)
    def set_model_paths(cls, v, values, field):
        """Set default model paths if not provided"""
        if v is None:
            models_dir = values.get("MODELS_DIR", Path("./models"))
            suffix = "_lite" if values.get("USE_LIGHTWEIGHT_MODELS", True) else ""
            
            filename_map = {
                "MODEL1_PATH": f"model1_forecaster{suffix}.onnx",
                "MODEL2_PATH": f"model2_decision{suffix}.onnx",
                "SCALER_PATH": "scaler.pkl",
                "CONFIG_PATH": "config.pkl"
            }
            
            return models_dir / filename_map.get(field.name, "unknown.pkl")
        return Path(v) if v else None
    
    # ========== Hardware Configuration ==========
    # GPIO Pin Configuration (BCM numbering)
    RELAY_PINS: List[int] = Field(
        default=[17, 27, 22, 23],
        description="GPIO pins for relay control (BCM numbering)"
    )
    
    @validator("RELAY_PINS", pre=True)
    def parse_relay_pins(cls, v):
        if isinstance(v, str):
            # Parse "[17,27,22,23]" or "17,27,22,23"
            v = v.strip('[]')
            return [int(pin.strip()) for pin in v.split(',')]
        return v
    
    # Smart Meter (PZEM-004T) Configuration
    SMART_METER_PORT: str = Field(
        default="/dev/ttyUSB0",
        description="Serial port for PZEM-004T smart meter"
    )
    SMART_METER_BAUDRATE: int = Field(default=9600)
    SMART_METER_ADDRESS: int = Field(
        default=0xF8,
        description="ModBus address of PZEM-004T"
    )
    
    # DHT22 Temperature/Humidity Sensor
    DHT22_PIN: int = Field(
        default=4,
        description="GPIO pin for DHT22 data line (BCM numbering)"
    )
    
    # ADS1115 I2C Configuration (for current sensors)
    ADS1115_ENABLED: bool = Field(
        default=False,
        description="Enable ADS1115 ADC for current sensors"
    )
    ADS1115_ADDRESS: int = Field(
        default=0x48,
        description="I2C address of ADS1115"
    )
    
    # ========== Sensor Reading Configuration ==========
    SENSOR_READING_INTERVAL: int = Field(
        default=5,
        description="Sensor reading interval in seconds"
    )
    DATA_UPLOAD_INTERVAL: int = Field(
        default=900,
        description="Data upload/sync interval in seconds (15 min default)"
    )
    
    # ========== Data Storage ==========
    DATA_DIR: Path = Field(default=Path("./data"))
    BUFFER_MAX_RECORDS: int = Field(
        default=10000,
        description="Maximum buffered records before cleanup"
    )
    DATA_RETENTION_DAYS: int = Field(
        default=30,
        description="Local data retention in days"
    )
    
    # ========== ML Model Configuration ==========
    LOOKBACK: int = Field(
        default=96,
        description="Lookback window (24h @ 15min intervals)"
    )
    HORIZON: int = Field(
        default=4,
        description="Forecast horizon (1h @ 15min intervals)"
    )
    INPUT_FEATURES: int = Field(default=16)
    
    # Load classification thresholds
    LOAD_THRESHOLD_LOW: float = Field(
        default=0.308,
        description="Low load threshold in kW (33rd percentile)"
    )
    LOAD_THRESHOLD_HIGH: float = Field(
        default=1.140,
        description="High load threshold in kW (66th percentile)"
    )
    
    # Feature columns (must match training)
    FEATURE_COLS: List[str] = Field(
        default=[
            'Global_active_power',
            'Global_reactive_power',
            'Voltage',
            'Global_intensity',
            'Sub_metering_1',
            'Sub_metering_2',
            'Sub_metering_3',
            'hour_sin',
            'hour_cos',
            'dow_sin',
            'dow_cos',
            'is_weekend',
            'Global_active_power_rolling_mean',
            'Global_active_power_rolling_std',
            'Global_active_power_lag_1h',
            'Global_active_power_lag_24h'
        ]
    )
    TARGET_COL: str = 'Global_active_power'
    
    # ========== Performance Configuration ==========
    BATCH_SIZE: int = Field(
        default=8,
        description="Inference batch size (reduced for edge)"
    )
    MAX_INFERENCE_TIME: float = Field(
        default=2.0,
        description="Max inference time in seconds"
    )
    CONFIDENCE_THRESHOLD: float = Field(
        default=0.7,
        description="Confidence threshold for predictions"
    )
    
    # ========== Logging Configuration ==========
    LOG_LEVEL: str = Field(
        default="INFO",
        description="Logging level: DEBUG, INFO, WARNING, ERROR, CRITICAL"
    )
    LOG_FILE: str = Field(
        default="logs/edge_server.log",
        description="Log file path"
    )
    
    # ========== Rate Limiting ==========
    RATE_LIMIT_PER_MINUTE: int = Field(
        default=60,
        description="API rate limit per minute"
    )
    
    # ========== System Monitoring ==========
    ENABLE_SYSTEM_MONITORING: bool = Field(
        default=True,
        description="Enable system resource monitoring"
    )
    CPU_TEMP_WARNING_THRESHOLD: float = Field(
        default=75.0,
        description="CPU temperature warning threshold (°C)"
    )
    CPU_TEMP_CRITICAL_THRESHOLD: float = Field(
        default=85.0,
        description="CPU temperature critical threshold (°C)"
    )
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# ============================================================================
# Global Settings Instance
# ============================================================================

settings = Settings()


# ============================================================================
# Validation & Logging
# ============================================================================

def validate_settings():
    """Validate settings on module import"""
    import logging
    logger = logging.getLogger(__name__)
    
    warnings = []
    errors = []
    
    # Check directories
    if not settings.MODELS_DIR.exists():
        warnings.append(f"Models directory does not exist: {settings.MODELS_DIR}")
    
    if not settings.DATA_DIR.exists():
        settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
        warnings.append(f"Created data directory: {settings.DATA_DIR}")
    
    # Check model files
    if not settings.MODEL1_PATH.exists():
        warnings.append(f"Model-1 not found: {settings.MODEL1_PATH}")
    
    if not settings.SCALER_PATH.exists():
        warnings.append(f"Scaler not found: {settings.SCALER_PATH}")
    
    # Check cloud configuration
    if settings.CLOUD_SYNC_ENABLED:
        if not settings.CLOUD_API_URL:
            errors.append("Cloud sync enabled but CLOUD_API_URL not set")
        if not settings.CLOUD_API_KEY:
            errors.append("Cloud sync enabled but CLOUD_API_KEY not set")
    
    # Check hardware configuration
    if len(settings.RELAY_PINS) == 0:
        warnings.append("No relay pins configured")
    
    # Log warnings and errors
    for warning in warnings:
        logger.warning(f"⚠️  {warning}")
    
    for error in errors:
        logger.error(f"❌ {error}")
    
    if errors:
        raise ValueError(f"Configuration errors: {errors}")


# Run validation
try:
    validate_settings()
except Exception as e:
    print(f"Configuration validation failed: {e}")


# Log configuration summary
import logging
logger = logging.getLogger(__name__)
logger.info(f"Configuration loaded for device: {settings.DEVICE_ID}")
logger.info(f"Server will run on port: {settings.PORT}")
logger.info(f"Database: {settings.DATABASE_URL}")
logger.info(f"Cloud sync: {'Enabled' if settings.CLOUD_SYNC_ENABLED else 'Disabled'}")
logger.info(f"Hardware: {len(settings.RELAY_PINS)} relays configured")