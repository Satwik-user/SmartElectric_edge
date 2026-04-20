"""
Data Validators

Validates incoming data from MQTT and API requests.
"""

from typing import Optional

from app.config import settings


def validate_appliance_name(name: str) -> bool:
    """Check if appliance name is valid."""
    return name.lower().strip() in settings.APPLIANCE_NAMES


def validate_power_reading(power: Optional[float]) -> bool:
    """Validate a power reading is within reasonable bounds."""
    if power is None:
        return False
    return 0 <= power <= 10000  # 0W to 10kW


def validate_current_reading(current: Optional[float]) -> bool:
    """Validate a current reading is within SCT-013 range."""
    if current is None:
        return False
    return 0 <= current <= 30  # SCT-013-030 max = 30A


def validate_temperature(temp: Optional[float]) -> bool:
    """Validate temperature is within DHT22 range."""
    if temp is None:
        return True  # Optional
    return -40 <= temp <= 80  # DHT22 range


def validate_humidity(humidity: Optional[float]) -> bool:
    """Validate humidity is within DHT22 range."""
    if humidity is None:
        return True  # Optional
    return 0 <= humidity <= 100
