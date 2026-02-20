"""
SmartElectric Edge API Version 1

REST API endpoints for Jetson Nano:
- Sensor data management
- Dashboard aggregations
- Relay control
- Hardware status monitoring
"""

from app.api.v1 import sensor, dashboard, control, hardware

__all__ = [
    "sensor",
    "dashboard",
    "control",
    "hardware"
]