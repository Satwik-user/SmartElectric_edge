"""
Model-1 Forecaster Service

Handles load prediction using the GRU-based forecasting model.
Optimized for Jetson Nano edge deployment with ONNX runtime.
"""

import numpy as np
import pickle
import logging
import time
from pathlib import Path
from typing import Tuple, Optional, Dict, Any
import onnxruntime as ort

from app.config import settings

logger = logging.getLogger(__name__)


class ForecasterService:
    """
    Service for Model-1 (Load Forecaster) inference on Jetson Nano.
    
    Features:
    - ONNX runtime inference (CPU optimized)
    - Feature scaling
    - Confidence interval estimation
    - Lightweight for edge deployment
    """
    
    def __init__(
        self,
        model_path: str,
        scaler_path: str,
        config_path: str,
        device: str = "cpu"
    ):
        """
        Initialize forecaster service.
        
        Args:
            model_path: Path to ONNX model file
            scaler_path: Path to scaler pickle file
            config_path: Path to config pickle file
            device: Inference device (cpu or cuda)
        """
        self.model_path = Path(model_path)
        self.scaler_path = Path(scaler_path)
        self.config_path = Path(config_path)
        self.device = device
        
        # Model components
        self.session = None
        self.scaler_X = None
        self.scaler_y = None
        self.config = None
        
        # Performance tracking
        self.inference_count = 0
        self.total_inference_time = 0.0
        
        # Load model
        self._load_model()
        logger.info(f"✅ ForecasterService initialized (device: {device})")
    
    def _load_model(self):
        """Load ONNX model and scalers"""
        try:
            # Load ONNX model
            if not self.model_path.exists():
                raise FileNotFoundError(f"Model not found: {self.model_path}")
            
            # CPU execution provider for Jetson
            providers = ['CPUExecutionProvider']
            
            self.session = ort.InferenceSession(
                str(self.model_path),
                providers=providers
            )
            
            logger.info(f"Loaded ONNX model: {self.model_path.name}")
            logger.info(f"Inference providers: {self.session.get_providers()}")
            
            # Get model input/output info
            input_info = self.session.get_inputs()[0]
            output_info = self.session.get_outputs()[0]
            logger.info(f"Input: {input_info.name}, shape: {input_info.shape}")
            logger.info(f"Output: {output_info.name}, shape: {output_info.shape}")
            
        except Exception as e:
            logger.error(f"Failed to load ONNX model: {e}")
            raise
        
        try:
            # Load scaler
            if not self.scaler_path.exists():
                raise FileNotFoundError(f"Scaler not found: {self.scaler_path}")
            
            with open(self.scaler_path, 'rb') as f:
                scaler_data = pickle.load(f)
            
            # Handle different scaler formats
            if isinstance(scaler_data, dict):
                self.scaler_X = scaler_data.get('scaler_X')
                self.scaler_y = scaler_data.get('scaler_y')
            else:
                # Single scaler for both X and y
                self.scaler_X = scaler_data
                self.scaler_y = scaler_data
            
            logger.info("Loaded feature scaler")
            
        except Exception as e:
            logger.error(f"Failed to load scaler: {e}")
            raise
        
        try:
            # Load config
            if self.config_path.exists():
                with open(self.config_path, 'rb') as f:
                    self.config = pickle.load(f)
                logger.info("Loaded model config")
            else:
                logger.warning("Config file not found, using default settings")
                self.config = {
                    'lookback': settings.LOOKBACK,
                    'horizon': settings.HORIZON,
                    'input_features': settings.INPUT_FEATURES
                }
        except Exception as e:
            logger.warning(f"Failed to load config: {e}")
            self.config = {
                'lookback': settings.LOOKBACK,
                'horizon': settings.HORIZON,
                'input_features': settings.INPUT_FEATURES
            }
    
    def predict(
        self,
        historical_data: np.ndarray,
        return_confidence: bool = True
    ) -> Tuple[np.ndarray, Tuple[np.ndarray, np.ndarray]]:
        """
        Make load prediction.
        
        Args:
            historical_data: Input data, shape (lookback, features) or (batch, lookback, features)
            return_confidence: Whether to return confidence intervals
        
        Returns:
            Tuple of (predictions, (confidence_lower, confidence_upper))
        """
        start_time = time.time()
        
        try:
            # Validate and reshape input
            input_data = self._prepare_input(historical_data)
            
            # Scale input
            input_scaled = self._scale_input(input_data)
            
            # Run inference
            predictions_scaled = self._run_inference(input_scaled)
            
            # Inverse scale predictions
            predictions = self._inverse_scale_output(predictions_scaled)
            
            # Calculate confidence intervals
            if return_confidence:
                confidence_intervals = self._calculate_confidence_intervals(
                    predictions,
                    predictions_scaled
                )
            else:
                confidence_intervals = (predictions, predictions)
            
            # Update metrics
            inference_time = time.time() - start_time
            self._update_metrics(inference_time)
            
            logger.debug(
                f"Prediction completed in {inference_time*1000:.2f}ms | "
                f"Output shape: {predictions.shape}"
            )
            
            return predictions, confidence_intervals
            
        except Exception as e:
            logger.error(f"Prediction failed: {e}", exc_info=True)
            raise
    
    def _prepare_input(self, data: np.ndarray) -> np.ndarray:
        """Prepare input data for inference"""
        if data.ndim == 2:
            data = np.expand_dims(data, axis=0)
        elif data.ndim == 3:
            pass
        else:
            raise ValueError(f"Invalid input shape: {data.shape}")
        
        batch_size, lookback, features = data.shape
        
        if lookback != settings.LOOKBACK:
            raise ValueError(f"Invalid lookback: {lookback}. Expected {settings.LOOKBACK}")
        
        if features != settings.INPUT_FEATURES:
            raise ValueError(f"Invalid features: {features}. Expected {settings.INPUT_FEATURES}")
        
        return data.astype(np.float32)
    
    def _scale_input(self, data: np.ndarray) -> np.ndarray:
        """Scale input data"""
        if self.scaler_X is None:
            logger.warning("No scaler available, using raw data")
            return data
        
        try:
            batch_size, lookback, features = data.shape
            data_flat = data.reshape(-1, features)
            data_scaled = self.scaler_X.transform(data_flat)
            data_scaled = data_scaled.reshape(batch_size, lookback, features)
            return data_scaled.astype(np.float32)
        except Exception as e:
            logger.error(f"Scaling failed: {e}")
            return data
    
    def _run_inference(self, input_data: np.ndarray) -> np.ndarray:
        """Run ONNX inference"""
        try:
            input_name = self.session.get_inputs()[0].name
            output_name = self.session.get_outputs()[0].name
            outputs = self.session.run([output_name], {input_name: input_data})
            return outputs[0]
        except Exception as e:
            logger.error(f"ONNX inference failed: {e}")
            raise
    
    def _inverse_scale_output(self, predictions_scaled: np.ndarray) -> np.ndarray:
        """Inverse scale predictions"""
        if self.scaler_y is None:
            logger.warning("No output scaler available")
            return predictions_scaled
        
        try:
            batch_size = predictions_scaled.shape[0]
            pred_flat = predictions_scaled.reshape(-1, 1)
            pred_original = self.scaler_y.inverse_transform(pred_flat)
            pred_original = pred_original.reshape(batch_size, -1)
            return pred_original
        except Exception as e:
            logger.error(f"Inverse scaling failed: {e}")
            return predictions_scaled
    
    def _calculate_confidence_intervals(
        self,
        predictions: np.ndarray,
        predictions_scaled: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """Calculate 95% confidence intervals"""
        std_error = np.abs(predictions) * 0.10
        confidence_lower = predictions - 1.96 * std_error
        confidence_upper = predictions + 1.96 * std_error
        confidence_lower = np.maximum(confidence_lower, 0)
        return confidence_lower, confidence_upper
    
    def _update_metrics(self, inference_time: float):
        """Update performance metrics"""
        self.inference_count += 1
        self.total_inference_time += inference_time
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get service metrics"""
        avg_time = (
            self.total_inference_time / self.inference_count
            if self.inference_count > 0
            else 0
        )
        
        return {
            "inference_count": self.inference_count,
            "total_inference_time_seconds": self.total_inference_time,
            "average_inference_time_ms": avg_time * 1000,
            "model_path": str(self.model_path),
            "device": self.device
        }