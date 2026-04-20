"""
SmartElectric Configuration Module

Loads configuration from environment variables / .env file
using Pydantic Settings for validation and type safety.
"""

import json
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Application
    APP_NAME: str = "SmartElectric API"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = True

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Database
    DATABASE_URL: str = "sqlite:///edge/data/edge_iot.db"
    DATABASE_PATH: str = "../edge/data/edge_iot.db"

    # MQTT Broker
    MQTT_BROKER_HOST: str = "localhost"
    MQTT_BROKER_PORT: int = 1883
    MQTT_CLIENT_ID: str = "smartelectric-fastapi"
    MQTT_TOPIC_PREFIX: str = "smartelectric"

    # Energy Configuration
    TARIFF_RATE: float = 6.50  # INR per kWh
    VOLTAGE: float = 230.0  # Mains voltage (India)

    # Security
    API_KEY: str = "your-secret-api-key-here"
    ENABLE_AUTH: bool = False

    # Logging
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "../edge/logs/fastapi.log"

    # CORS
    CORS_ORIGINS: str = '["*"]'

    # Appliance Configuration
    APPLIANCE_NAMES: List[str] = ["light", "tv", "fridge", "fan"]

    @property
    def cors_origins_list(self) -> List[str]:
        """Parse CORS origins from JSON string."""
        try:
            return json.loads(self.CORS_ORIGINS)
        except (json.JSONDecodeError, TypeError):
            return ["*"]

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True


# Global settings instance
settings = Settings()
