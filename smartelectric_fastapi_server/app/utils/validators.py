"""
Input Validation Utilities

Validators for API inputs, sensor data, and user input.
"""

import re
import numpy as np
from typing import Optional, Tuple, List, Any
from datetime import datetime, timedelta
import logging

from app.config import settings

logger = logging.getLogger(__name__)


# ============================================================================
# Device & Appliance Validation
# ============================================================================

def validate_device_id(device_id: str) -> Tuple[bool, Optional[str]]:
    """
    Validate device ID format.
    
    Args:
        device_id: Device identifier
    
    Returns:
        Tuple of (is_valid, error_message)
    
    Rules:
    - 3-50 characters
    - Alphanumeric, underscore, hyphen only
    - Must start with letter or number
    
    Example:
        >>> validate_device_id("jetson_nano_001")
        (True, None)
        >>> validate_device_id("@invalid")
        (False, "Invalid device ID format")
    """
    if not device_id:
        return False, "Device ID is required"
    
    if len(device_id) < 3 or len(device_id) > 50:
        return False, "Device ID must be 3-50 characters"
    
    pattern = r'^[a-zA-Z0-9][a-zA-Z0-9_-]*$'
    if not re.match(pattern, device_id):
        return False, "Device ID must start with letter/number and contain only alphanumeric, underscore, hyphen"
    
    return True, None


def validate_appliance_id(appliance_id: str) -> Tuple[bool, Optional[str]]:
    """
    Validate appliance ID format.
    
    Same rules as device ID.
    """
    return validate_device_id(appliance_id)


# ============================================================================
# Timestamp Validation
# ============================================================================

def validate_timestamp(
    timestamp: Any,
    allow_future: bool = False,
    max_age_hours: Optional[int] = None
) -> Tuple[bool, Optional[str]]:
    """
    Validate timestamp.
    
    Args:
        timestamp: Timestamp (datetime, string, or unix timestamp)
        allow_future: Allow future timestamps
        max_age_hours: Maximum age in hours (optional)
    
    Returns:
        Tuple of (is_valid, error_message)
    
    Example:
        >>> validate_timestamp(datetime.utcnow())
        (True, None)
        >>> validate_timestamp("2026-01-01T12:00:00Z")
        (True, None)
    """
    try:
        # Convert to datetime
        if isinstance(timestamp, str):
            dt = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        elif isinstance(timestamp, (int, float)):
            dt = datetime.fromtimestamp(timestamp)
        elif isinstance(timestamp, datetime):
            dt = timestamp
        else:
            return False, f"Invalid timestamp type: {type(timestamp)}"
        
        now = datetime.utcnow()
        
        # Check if future
        if not allow_future and dt > now:
            return False, "Timestamp cannot be in the future"
        
        # Check age
        if max_age_hours:
            age = now - dt
            if age > timedelta(hours=max_age_hours):
                return False, f"Timestamp too old (max age: {max_age_hours} hours)"
        
        return True, None
    
    except Exception as e:
        return False, f"Invalid timestamp: {str(e)}"


def validate_timestamp_range(
    start_time: datetime,
    end_time: datetime,
    max_range_days: int = 365
) -> Tuple[bool, Optional[str]]:
    """
    Validate timestamp range.
    
    Args:
        start_time: Start timestamp
        end_time: End timestamp
        max_range_days: Maximum range in days
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if start_time >= end_time:
        return False, "Start time must be before end time"
    
    range_days = (end_time - start_time).days
    if range_days > max_range_days:
        return False, f"Time range exceeds maximum ({max_range_days} days)"
    
    return True, None


# ============================================================================
# Numeric Value Validation
# ============================================================================

def validate_load_value(
    load_kw: float,
    min_value: float = 0.0,
    max_value: float = 100.0
) -> Tuple[bool, Optional[str]]:
    """
    Validate load value (kilowatts).
    
    Args:
        load_kw: Load value in kilowatts
        min_value: Minimum allowed value
        max_value: Maximum allowed value
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    try:
        load = float(load_kw)
        
        if np.isnan(load) or np.isinf(load):
            return False, "Load value is NaN or Inf"
        
        if load < min_value:
            return False, f"Load value too low (min: {min_value} kW)"
        
        if load > max_value:
            return False, f"Load value too high (max: {max_value} kW)"
        
        return True, None
    
    except (ValueError, TypeError) as e:
        return False, f"Invalid load value: {str(e)}"


def validate_voltage(voltage: float) -> Tuple[bool, Optional[str]]:
    """Validate voltage value (typically 110-240V)"""
    return validate_range(voltage, 0, 500, "Voltage")


def validate_current(current: float) -> Tuple[bool, Optional[str]]:
    """Validate current value (Amperes)"""
    return validate_range(current, 0, 100, "Current")


def validate_power_factor(power_factor: float) -> Tuple[bool, Optional[str]]:
    """Validate power factor (0-1)"""
    return validate_range(power_factor, 0, 1, "Power factor")


def validate_temperature(temperature: float) -> Tuple[bool, Optional[str]]:
    """Validate temperature (-50 to 100°C)"""
    return validate_range(temperature, -50, 100, "Temperature")


def validate_humidity(humidity: float) -> Tuple[bool, Optional[str]]:
    """Validate humidity (0-100%)"""
    return validate_range(humidity, 0, 100, "Humidity")


def validate_range(
    value: float,
    min_val: float,
    max_val: float,
    name: str = "Value"
) -> Tuple[bool, Optional[str]]:
    """Generic range validator"""
    try:
        val = float(value)
        
        if np.isnan(val) or np.isinf(val):
            return False, f"{name} is NaN or Inf"
        
        if val < min_val or val > max_val:
            return False, f"{name} must be between {min_val} and {max_val}"
        
        return True, None
    
    except (ValueError, TypeError):
        return False, f"Invalid {name.lower()}: not a number"


# ============================================================================
# Array Validation
# ============================================================================

def validate_feature_array(
    features: np.ndarray,
    expected_shape: Optional[Tuple[int, ...]] = None
) -> Tuple[bool, Optional[str]]:
    """
    Validate feature array for model inference.
    
    Args:
        features: Feature array
        expected_shape: Expected shape (optional)
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not isinstance(features, np.ndarray):
        return False, f"Features must be numpy array, got {type(features)}"
    
    # Check shape
    if expected_shape is None:
        expected_shape = (settings.LOOKBACK, settings.INPUT_FEATURES)
    
    if features.shape != expected_shape:
        return False, f"Invalid shape: {features.shape}, expected {expected_shape}"
    
    # Check data type
    if features.dtype not in [np.float32, np.float64]:
        return False, f"Invalid dtype: {features.dtype}, expected float32/float64"
    
    # Check for NaN
    if np.isnan(features).any():
        nan_count = np.isnan(features).sum()
        return False, f"Contains {nan_count} NaN values"
    
    # Check for Inf
    if np.isinf(features).any():
        inf_count = np.isinf(features).sum()
        return False, f"Contains {inf_count} Inf values"
    
    return True, None


# ============================================================================
# Complex Object Validation
# ============================================================================

def validate_sensor_reading(reading: dict) -> Tuple[bool, Optional[str]]:
    """
    Validate complete sensor reading dictionary.
    
    Args:
        reading: Sensor reading dictionary
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Required fields
    required_fields = ['device_id', 'timestamp', 'load_kw']
    
    for field in required_fields:
        if field not in reading:
            return False, f"Missing required field: {field}"
    
    # Validate device ID
    is_valid, error = validate_device_id(reading['device_id'])
    if not is_valid:
        return False, f"device_id: {error}"
    
    # Validate timestamp
    is_valid, error = validate_timestamp(reading['timestamp'], allow_future=False)
    if not is_valid:
        return False, f"timestamp: {error}"
    
    # Validate load
    is_valid, error = validate_load_value(reading['load_kw'])
    if not is_valid:
        return False, f"load_kw: {error}"
    
    # Validate optional fields
    if 'voltage' in reading and reading['voltage'] is not None:
        is_valid, error = validate_voltage(reading['voltage'])
        if not is_valid:
            return False, f"voltage: {error}"
    
    if 'current' in reading and reading['current'] is not None:
        is_valid, error = validate_current(reading['current'])
        if not is_valid:
            return False, f"current: {error}"
    
    if 'temperature' in reading and reading['temperature'] is not None:
        is_valid, error = validate_temperature(reading['temperature'])
        if not is_valid:
            return False, f"temperature: {error}"
    
    if 'humidity' in reading and reading['humidity'] is not None:
        is_valid, error = validate_humidity(reading['humidity'])
        if not is_valid:
            return False, f"humidity: {error}"
    
    return True, None


def validate_batch_readings(readings: List[dict]) -> Tuple[bool, List[str]]:
    """
    Validate batch of sensor readings.
    
    Args:
        readings: List of sensor reading dictionaries
    
    Returns:
        Tuple of (all_valid, list_of_errors)
    """
    errors = []
    
    for i, reading in enumerate(readings):
        is_valid, error = validate_sensor_reading(reading)
        if not is_valid:
            errors.append(f"Reading {i}: {error}")
    
    return len(errors) == 0, errors


# ============================================================================
# String Sanitization
# ============================================================================

def sanitize_string(
    text: str,
    max_length: int = 1000,
    allow_special_chars: bool = False
) -> str:
    """
    Sanitize user input string.
    
    Args:
        text: Input text
        max_length: Maximum length
        allow_special_chars: Allow special characters
    
    Returns:
        Sanitized string
    """
    if not text:
        return ""
    
    # Convert to string
    text = str(text)
    
    # Truncate
    text = text[:max_length]
    
    # Remove null bytes
    text = text.replace('\x00', '')
    
    # Remove control characters
    text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\r\t')
    
    # Strip whitespace
    text = text.strip()
    
    # Remove special characters if not allowed
    if not allow_special_chars:
        text = re.sub(r'[^\w\s\-_.,!?@]', '', text)
    
    return text


# ============================================================================
# Email & Password Validation
# ============================================================================

def validate_email(email: str) -> Tuple[bool, Optional[str]]:
    """
    Validate email format.
    
    Args:
        email: Email address
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if not email:
        return False, "Email is required"
    
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    
    if not re.match(pattern, email):
        return False, "Invalid email format"
    
    if len(email) > 254:
        return False, "Email too long (max 254 characters)"
    
    return True, None


def validate_password_strength(password: str) -> Tuple[bool, Optional[str]]:
    """
    Validate password strength.
    
    Args:
        password: Password string
    
    Returns:
        Tuple of (is_valid, error_message)
    
    Requirements:
    - At least 8 characters
    - Contains uppercase letter
    - Contains lowercase letter
    - Contains digit
    - Contains special character
    """
    if not password:
        return False, "Password is required"
    
    if len(password) < 8:
        return False, "Password must be at least 8 characters"
    
    if not re.search(r'[A-Z]', password):
        return False, "Password must contain at least one uppercase letter"
    
    if not re.search(r'[a-z]', password):
        return False, "Password must contain at least one lowercase letter"
    
    if not re.search(r'\d', password):
        return False, "Password must contain at least one digit"
    
    if not re.search(r'[!@#$%^&*(),.?":{}|<>]', password):
        return False, "Password must contain at least one special character"
    
    return True, None


# ============================================================================
# API Input Validation
# ============================================================================

def validate_pagination(
    page: int,
    page_size: int,
    max_page_size: int = 1000
) -> Tuple[bool, Optional[str]]:
    """
    Validate pagination parameters.
    
    Args:
        page: Page number (1-indexed)
        page_size: Items per page
        max_page_size: Maximum allowed page size
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    if page < 1:
        return False, "Page must be >= 1"
    
    if page_size < 1:
        return False, "Page size must be >= 1"
    
    if page_size > max_page_size:
        return False, f"Page size exceeds maximum ({max_page_size})"
    
    return True, None


logger.info("Validation utilities loaded")