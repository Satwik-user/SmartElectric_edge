"""
Preprocessing Service

Feature engineering for Jetson Nano edge deployment.
Based on SmartElectric_local preprocessing.py
"""

import pandas as pd
import numpy as np
from typing import List, Dict, Tuple
from datetime import datetime
import logging

from app.config import settings

logger = logging.getLogger(__name__)


class PreprocessingService:
    """Data preprocessing and feature engineering for edge"""
    
    @staticmethod
    def add_time_features(df: pd.DataFrame) -> pd.DataFrame:
        """Add cyclical time encodings"""
        df = df.copy()
        
        hour = df.index.hour
        day_of_week = df.index.dayofweek
        
        # Cyclical encoding
        df['hour_sin'] = np.sin(2 * np.pi * hour / 24)
        df['hour_cos'] = np.cos(2 * np.pi * hour / 24)
        df['dow_sin'] = np.sin(2 * np.pi * day_of_week / 7)
        df['dow_cos'] = np.cos(2 * np.pi * day_of_week / 7)
        df['is_weekend'] = (day_of_week >= 5).astype(int)
        
        return df
    
    @staticmethod
    def add_rolling_features(
        df: pd.DataFrame,
        target_col: str = 'Global_active_power',
        window_size: int = 96
    ) -> pd.DataFrame:
        """Add rolling statistics"""
        df = df.copy()
        
        df[f'{target_col}_rolling_mean'] = df[target_col].rolling(
            window=window_size, min_periods=1
        ).mean()
        
        df[f'{target_col}_rolling_std'] = df[target_col].rolling(
            window=window_size, min_periods=1
        ).std().fillna(0)
        
        df[f'{target_col}_lag_1h'] = df[target_col].shift(4)
        df[f'{target_col}_lag_24h'] = df[target_col].shift(96)
        
        df = df.bfill()
        
        return df
    
    @staticmethod
    def prepare_inference_features(
        sensor_readings: List[Dict],
        feature_cols: List[str] = None
    ) -> np.ndarray:
        """
        Prepare features for model inference.
        
        Args:
            sensor_readings: List of sensor readings (96 readings)
            feature_cols: Feature column names
        
        Returns:
            Feature array (96, 16)
        """
        if feature_cols is None:
            feature_cols = settings.FEATURE_COLS
        
        df = pd.DataFrame(sensor_readings)
        
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            df = df.set_index('timestamp').sort_index()
        
        # Map load_kw to Global_active_power
        if 'load_kw' in df.columns and 'Global_active_power' not in df.columns:
            df['Global_active_power'] = df['load_kw']
        
        # Add time features
        df = PreprocessingService.add_time_features(df)
        
        # Add rolling features
        if 'Global_active_power' in df.columns:
            df = PreprocessingService.add_rolling_features(df)
        
        # Extract features
        try:
            features = df[feature_cols].values
            return features.astype(np.float32)
        except KeyError as e:
            logger.error(f"Missing feature columns: {e}")
            raise ValueError(f"Cannot extract features: {e}")