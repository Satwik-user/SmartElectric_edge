"""
SmartElectric Jetson Edge Server

Lightweight FastAPI server optimized for Jetson Nano with hardware integration.

Features:
- SQLite database (lightweight)
- Hardware sensor reading (PZEM-004T, DHT22, ADS1115)
- GPIO relay control
- Local ML inference (ONNX)
- Background sensor monitoring
- Optional cloud sync
- REST API for local network access
"""

__version__ = "1.0.0-jetson"
__author__ = "SmartElectric Team"
__license__ = "MIT"

# Package metadata
APP_NAME = "SmartElectric Jetson Edge Server"
APP_DESCRIPTION = "Edge server for energy monitoring and control on Jetson Nano"
DEVICE_TYPE = "jetson_nano"

# Import commonly used components
from app.config import settings

__all__ = [
    "settings",
    "__version__",
    "APP_NAME",
    "APP_DESCRIPTION",
    "DEVICE_TYPE"
]