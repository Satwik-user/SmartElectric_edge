"""
Feature Engineering Utilities

Helper functions for creating features from sensor data.
Based on SmartElectric_local preprocessing.py
"""

import numpy as np
import pandas as pd
from typing import List, Dict, Tuple, Optional, Union
from datetime import datetime, timedelta
import logging

from app.config import settings

logger = logging.getLogger(__name__)


# ============================================================================
# Time Features
# ============================================================================

def create_time_features(timestamps: Union[pd.DatetimeIndex, List[datetime]]) -> Dict[str, np.ndarray]:
    """
    Create cyclical time features from timestamps.
    
    Args:
        timestamps: List of datetime objects or DatetimeIndex
    
    Returns:
        Dictionary with time features:
        - hour_sin, hour_cos: Hour of day (cyclical)
        - dow_sin, dow_cos: Day of week (cyclical)
        - is_weekend: Weekend flag
    
    Example:
        >>> timestamps = pd.date_range('2026-01-01', periods=96, freq='15min')
        >>> features = create_time_features(timestamps)
        >>> features['hour_sin'].shape
        (96,)
    """
    if isinstance(timestamps, list):
        timestamps = pd.DatetimeIndex(timestamps)
    
    # Extract time components
    hour = timestamps.hour + timestamps.minute / 60.0  # Fractional hour
    day_of_week = timestamps.dayofweek
    
    # Cyclical encoding using sine/cosine
    features = {
        # Hour: 24-hour cycle
        'hour_sin': np.sin(2 * np.pi * hour / 24),
        'hour_cos': np.cos(2 * np.pi * hour / 24),
        
        # Day of week: 7-day cycle
        'dow_sin': np.sin(2 * np.pi * day_of_week / 7),
        'dow_cos': np.cos(2 * np.pi * day_of_week / 7),
        
        # Weekend flag (Saturday=5, Sunday=6)
        'is_weekend': (day_of_week >= 5).astype(int)
    }
    
    logger.debug(f"Created time features for {len(timestamps)} timestamps")
    
    return features


def create_time_features_single(timestamp: datetime) -> Dict[str, float]:
    """
    Create time features for a single timestamp.
    
    Args:
        timestamp: Single datetime object
    
    Returns:
        Dictionary with time features
    """
    hour = timestamp.hour + timestamp.minute / 60.0
    day_of_week = timestamp.weekday()
    
    return {
        'hour_sin': float(np.sin(2 * np.pi * hour / 24)),
        'hour_cos': float(np.cos(2 * np.pi * hour / 24)),
        'dow_sin': float(np.sin(2 * np.pi * day_of_week / 7)),
        'dow_cos': float(np.cos(2 * np.pi * day_of_week / 7)),
        'is_weekend': int(day_of_week >= 5)
    }


# ============================================================================
# Rolling Features
# ============================================================================

def create_rolling_features(
    values: np.ndarray,
    window_size: int = 96
) -> Dict[str, np.ndarray]:
    """
    Create rolling statistics features.
    
    Args:
        values: Array of values (e.g., load readings)
        window_size: Rolling window size (default: 96 = 24h @ 15min)
    
    Returns:
        Dictionary with rolling features:
        - rolling_mean: Rolling average
        - rolling_std: Rolling standard deviation
    
    Example:
        >>> load_values = np.random.rand(200)
        >>> features = create_rolling_features(load_values, window_size=96)
    """
    df = pd.DataFrame({'value': values})
    
    features = {
        'rolling_mean': df['value'].rolling(
            window=window_size,
            min_periods=1
        ).mean().values,
        
        'rolling_std': df['value'].rolling(
            window=window_size,
            min_periods=1
        ).std().fillna(0).values
    }
    
    logger.debug(f"Created rolling features (window={window_size})")
    
    return features


def create_rolling_features_realtime(
    current_value: float,
    historical_values: List[float],
    window_size: int = 96
) -> Dict[str, float]:
    """
    Create rolling features for real-time inference.
    
    Args:
        current_value: Current value
        historical_values: List of historical values
        window_size: Rolling window size
    
    Returns:
        Dictionary with rolling features
    """
    # Combine historical and current
    all_values = historical_values + [current_value]
    
    # Take last window_size values
    window_values = all_values[-window_size:]
    
    return {
        'rolling_mean': float(np.mean(window_values)),
        'rolling_std': float(np.std(window_values))
    }


# ============================================================================
# Lag Features
# ============================================================================

def create_lag_features(
    values: np.ndarray,
    lags: List[int] = [4, 96]
) -> Dict[str, np.ndarray]:
    """
    Create lag features (past values).
    
    Args:
        values: Array of values
        lags: List of lag periods (in timesteps)
              Default: [4, 96] = [1 hour, 24 hours] at 15-min intervals
    
    Returns:
        Dictionary with lag features
    
    Example:
        >>> load_values = np.random.rand(200)
        >>> features = create_lag_features(load_values, lags=[4, 96])
        >>> features['lag_1h'].shape
        (200,)
    """
    df = pd.DataFrame({'value': values})
    
    features = {}
    
    lag_names = {
        4: 'lag_1h',    # 1 hour
        96: 'lag_24h',  # 24 hours
        672: 'lag_7d'   # 7 days
    }
    
    for lag in lags:
        name = lag_names.get(lag, f'lag_{lag}')
        features[name] = df['value'].shift(lag).fillna(method='bfill').values
    
    logger.debug(f"Created lag features: {list(features.keys())}")
    
    return features


def create_lag_features_realtime(
    historical_values: List[float],
    lags: List[int] = [4, 96]
) -> Dict[str, float]:
    """
    Create lag features for real-time inference.
    
    Args:
        historical_values: List of historical values (most recent last)
        lags: List of lag periods
    
    Returns:
        Dictionary with lag features
    """
    features = {}
    
    lag_names = {
        4: 'lag_1h',
        96: 'lag_24h',
        672: 'lag_7d'
    }
    
    for lag in lags:
        name = lag_names.get(lag, f'lag_{lag}')
        
        # Get value at lag position (if available)
        if len(historical_values) >= lag:
            features[name] = float(historical_values[-lag])
        else:
            # Not enough history, use first available value
            features[name] = float(historical_values[0]) if historical_values else 0.0
    
    return features


# ============================================================================
# Complete Feature Engineering
# ============================================================================

def prepare_model_input(
    sensor_readings: List[Dict],
    lookback: int = 96
) -> np.ndarray:
    """
    Prepare complete feature array for model inference.
    
    Args:
        sensor_readings: List of sensor reading dictionaries
                        Each dict must have: timestamp, load_kw, voltage, etc.
        lookback: Number of timesteps (default: 96)
    
    Returns:
        Feature array of shape (lookback, 16)
    
    Raises:
        ValueError: If insufficient readings or missing features
    """
    if len(sensor_readings) < lookback:
        raise ValueError(
            f"Insufficient readings: need {lookback}, got {len(sensor_readings)}"
        )
    
    # Take last lookback readings
    readings = sensor_readings[-lookback:]
    
    # Convert to DataFrame
    df = pd.DataFrame(readings)
    
    # Ensure timestamp is datetime
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp').sort_index()
    
    # Extract base features
    base_features = [
        'Global_active_power',
        'Global_reactive_power',
        'Voltage',
        'Global_intensity',
        'Sub_metering_1',
        'Sub_metering_2',
        'Sub_metering_3'
    ]
    
    # Check if we have load_kw instead of Global_active_power
    if 'load_kw' in df.columns and 'Global_active_power' not in df.columns:
        df['Global_active_power'] = df['load_kw']
    
    # Fill missing base features with defaults
    for col in base_features:
        if col not in df.columns:
            logger.warning(f"Missing feature: {col}, filling with 0")
            df[col] = 0
    
    # Create time features
    time_features = create_time_features(df.index)
    for name, values in time_features.items():
        df[name] = values
    
    # Create rolling features
    rolling_features = create_rolling_features(
        df['Global_active_power'].values,
        window_size=96
    )
    df['Global_active_power_rolling_mean'] = rolling_features['rolling_mean']
    df['Global_active_power_rolling_std'] = rolling_features['rolling_std']
    
    # Create lag features
    lag_features = create_lag_features(
        df['Global_active_power'].values,
        lags=[4, 96]
    )
    df['Global_active_power_lag_1h'] = lag_features['lag_1h']
    df['Global_active_power_lag_24h'] = lag_features['lag_24h']
    
    # Extract features in correct order
    feature_array = df[settings.FEATURE_COLS].values
    
    logger.debug(f"Prepared model input: shape={feature_array.shape}")
    
    return feature_array.astype(np.float32)


def extract_features_from_readings(
    readings: List[Dict],
    target_col: str = 'load_kw'
) -> pd.DataFrame:
    """
    Extract all features from raw sensor readings.
    
    Args:
        readings: List of sensor reading dictionaries
        target_col: Name of target column
    
    Returns:
        DataFrame with all engineered features
    """
    # Convert to DataFrame
    df = pd.DataFrame(readings)
    
    # Ensure timestamp
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df = df.set_index('timestamp').sort_index()
    
    # Map load_kw to Global_active_power if needed
    if target_col in df.columns and 'Global_active_power' not in df.columns:
        df['Global_active_power'] = df[target_col]
    
    # Create time features
    time_features = create_time_features(df.index)
    for name, values in time_features.items():
        df[name] = values
    
    # Create rolling features
    if 'Global_active_power' in df.columns:
        rolling_features = create_rolling_features(df['Global_active_power'].values)
        df['Global_active_power_rolling_mean'] = rolling_features['rolling_mean']
        df['Global_active_power_rolling_std'] = rolling_features['rolling_std']
        
        # Create lag features
        lag_features = create_lag_features(df['Global_active_power'].values)
        for name, values in lag_features.items():
            df[f'Global_active_power_{name}'] = values
    
    return df


# ============================================================================
# Feature Validation
# ============================================================================

def validate_features(features: np.ndarray) -> Tuple[bool, Optional[str]]:
    """
    Validate feature array.
    
    Args:
        features: Feature array
    
    Returns:
        Tuple of (is_valid, error_message)
    """
    # Check shape
    expected_shape = (settings.LOOKBACK, settings.INPUT_FEATURES)
    if features.shape != expected_shape:
        return False, f"Invalid shape: {features.shape}, expected {expected_shape}"
    
    # Check for NaN
    if np.isnan(features).any():
        nan_count = np.isnan(features).sum()
        return False, f"Contains {nan_count} NaN values"
    
    # Check for Inf
    if np.isinf(features).any():
        inf_count = np.isinf(features).sum()
        return False, f"Contains {inf_count} Inf values"
    
    # Check data type
    if features.dtype not in [np.float32, np.float64]:
        return False, f"Invalid dtype: {features.dtype}, expected float32/float64"
    
    return True, None


# ============================================================================
# Feature Normalization
# ============================================================================

def normalize_features(
    features: np.ndarray,
    mean: Optional[np.ndarray] = None,
    std: Optional[np.ndarray] = None
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Normalize features using z-score normalization.
    
    Args:
        features: Feature array
        mean: Pre-computed mean (optional)
        std: Pre-computed std (optional)
    
    Returns:
        Tuple of (normalized_features, mean, std)
    """
    if mean is None:
        mean = np.mean(features, axis=0)
    
    if std is None:
        std = np.std(features, axis=0)
        std[std == 0] = 1  # Avoid division by zero
    
    normalized = (features - mean) / std
    
    return normalized, mean, std


def denormalize_features(
    normalized_features: np.ndarray,
    mean: np.ndarray,
    std: np.ndarray
) -> np.ndarray:
    """
    Denormalize features.
    
    Args:
        normalized_features: Normalized feature array
        mean: Mean used for normalization
        std: Std used for normalization
    
    Returns:
        Original scale features
    """
    return normalized_features * std + mean


# ============================================================================
# Feature Statistics
# ============================================================================

def get_feature_statistics(features: np.ndarray) -> Dict[str, Dict[str, float]]:
    """
    Calculate statistics for each feature.
    
    Args:
        features: Feature array (timesteps, features)
    
    Returns:
        Dictionary with statistics for each feature
    """
    stats = {}
    
    for i, feature_name in enumerate(settings.FEATURE_COLS):
        feature_values = features[:, i]
        
        stats[feature_name] = {
            'mean': float(np.mean(feature_values)),
            'std': float(np.std(feature_values)),
            'min': float(np.min(feature_values)),
            'max': float(np.max(feature_values)),
            'median': float(np.median(feature_values))
        }
    
    return stats


logger.info("Feature engineering utilities loaded")