"""
SmartElectric Utilities Package

Helper functions and utilities:
- Feature engineering
- Custom logging
- Input validation
"""

from app.utils.feature_engineering import (
    create_time_features,
    create_rolling_features,
    create_lag_features,
    prepare_model_input,
    extract_features_from_readings
)

from app.utils.logger import (
    setup_logging,
    get_logger,
    log_function_call,
    log_performance
)

from app.utils.validators import (
    validate_device_id,
    validate_timestamp,
    validate_load_value,
    validate_feature_array,
    validate_sensor_reading,
    sanitize_string,
    validate_email,
    validate_password_strength
)

__all__ = [
    # Feature Engineering
    "create_time_features",
    "create_rolling_features",
    "create_lag_features",
    "prepare_model_input",
    "extract_features_from_readings",
    
    # Logging
    "setup_logging",
    "get_logger",
    "log_function_call",
    "log_performance",
    
    # Validators
    "validate_device_id",
    "validate_timestamp",
    "validate_load_value",
    "validate_feature_array",
    "validate_sensor_reading",
    "sanitize_string",
    "validate_email",
    "validate_password_strength"
]