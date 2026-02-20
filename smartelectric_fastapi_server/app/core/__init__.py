"""
SmartElectric Core Package - Jetson Nano Edition

Core infrastructure components for edge deployment:
- Database connections (SQLite)
- MQTT client (not broker)
- Security & authentication
"""

from app.core.database import (
    engine,
    SessionLocal,
    Base,
    get_db,
    init_db,
    create_tables,
    check_db_connection,
    optimize_database
)
from app.core.mqtt_client import mqtt_client, MQTTClientEdge
from app.core.security import (
    create_access_token,
    verify_token,
    get_password_hash,
    verify_password,
    create_api_key
)

__all__ = [
    # Database
    "engine",
    "SessionLocal",
    "Base",
    "get_db",
    "init_db",
    "create_tables",
    "check_db_connection",
    "optimize_database",
    
    # MQTT
    "mqtt_client",
    "MQTTClientEdge",
    
    # Security
    "create_access_token",
    "verify_token",
    "get_password_hash",
    "verify_password",
    "create_api_key"
]