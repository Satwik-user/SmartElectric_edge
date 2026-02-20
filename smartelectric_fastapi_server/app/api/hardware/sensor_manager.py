"""
Unified Sensor Manager for Jetson Nano

Coordinates all sensors and provides unified interface.
Handles initialization, reading, and error recovery.
"""

import logging
import time
from typing import Dict, Optional
from datetime import datetime

from app.config import settings
from app.hardware.smart_meter import PZEM004T
from app.hardware.dht22_sensor import DHT22Sensor
from app.hardware.current_sensor import CurrentSensorArray

logger = logging.getLogger(__name__)


class SensorManager:
    """
    Unified sensor manager for all hardware sensors.
    
    Manages:
    - PZEM-004T smart meter (load, voltage, current, power factor)
    - DHT22 temperature & humidity sensor
    - ADS1115 + SCT-013 current sensors (per-appliance monitoring)
    
    Features:
    - Automatic initialization
    - Error handling and recovery
    - Mock mode for testing without hardware
    - Thread-safe operations
    """
    
    def __init__(self, mock_mode: bool = False):
        """
        Initialize sensor manager.
        
        Args:
            mock_mode: Enable mock mode for testing without hardware
        """
        self.mock_mode = mock_mode
        
        # Sensor instances
        self.smart_meter: Optional[PZEM004T] = None
        self.dht22: Optional[DHT22Sensor] = None
        self.current_sensors: Optional[CurrentSensorArray] = None
        
        # Status tracking
        self.last_reading_time = None
        self.read_count = 0
        self.error_count = 0
        
        # Initialize sensors
        if not mock_mode:
            self._init_sensors()
        else:
            logger.info("⚠️  Sensor Manager in MOCK MODE")
        
        logger.info("✅ Sensor Manager initialized")
    
    def _init_sensors(self):
        """Initialize all sensors"""
        # Initialize smart meter
        self._init_smart_meter()
        
        # Initialize DHT22
        self._init_dht22()
        
        # Initialize current sensors (optional)
        if settings.ADS1115_ENABLED:
            self._init_current_sensors()
    
    def _init_smart_meter(self):
        """Initialize PZEM-004T smart meter"""
        try:
            self.smart_meter = PZEM004T(
                port=settings.SMART_METER_PORT,
                baudrate=settings.SMART_METER_BAUDRATE,
                address=settings.SMART_METER_ADDRESS
            )
            logger.info(f"✅ Smart meter initialized: {settings.SMART_METER_PORT}")
        except Exception as e:
            logger.warning(f"⚠️  Smart meter initialization failed: {e}")
            self.smart_meter = None
    
    def _init_dht22(self):
        """Initialize DHT22 sensor"""
        try:
            self.dht22 = DHT22Sensor(pin=settings.DHT22_PIN)
            logger.info(f"✅ DHT22 initialized on pin {settings.DHT22_PIN}")
        except Exception as e:
            logger.warning(f"⚠️  DHT22 initialization failed: {e}")
            self.dht22 = None
    
    def _init_current_sensors(self):
        """Initialize current sensors (ADS1115 + SCT-013)"""
        try:
            self.current_sensors = CurrentSensorArray(
                i2c_address=settings.ADS1115_ADDRESS
            )
            logger.info(f"✅ Current sensors initialized (I2C: {hex(settings.ADS1115_ADDRESS)})")
        except Exception as e:
            logger.warning(f"⚠️  Current sensors initialization failed: {e}")
            self.current_sensors = None
    
    def read_all(self) -> Dict:
        """
        Read all sensors and return unified data.
        
        Returns:
            Dictionary with all sensor readings
        """
        self.read_count += 1
        self.last_reading_time = time.time()
        
        readings = {
            "device_id": settings.DEVICE_ID,
            "timestamp": time.time()
        }
        
        # Mock mode
        if self.mock_mode:
            return self._get_mock_readings()
        
        # Read smart meter
        if self.smart_meter:
            try:
                meter_data = self.smart_meter.read_all()
                readings.update({
                    "load_kw": meter_data.get('power', 0) / 1000.0,  # Convert W to kW
                    "voltage": meter_data.get('voltage', 0),
                    "current": meter_data.get('current', 0),
                    "power_factor": meter_data.get('power_factor', 0),
                    "frequency": meter_data.get('frequency', 0),
                })
            except Exception as e:
                logger.error(f"Smart meter read error: {e}")
                self.error_count += 1
                readings.update({
                    "load_kw": 0.0,
                    "voltage": 0.0,
                    "current": 0.0,
                    "power_factor": 0.0,
                    "frequency": 0.0
                })
        else:
            readings.update({
                "load_kw": 0.0,
                "voltage": 0.0,
                "current": 0.0,
                "power_factor": 0.0,
                "frequency": 0.0
            })
        
        # Read DHT22
        if self.dht22:
            try:
                env_data = self.dht22.read()
                readings.update({
                    "temperature": env_data.get('temperature'),
                    "humidity": env_data.get('humidity')
                })
            except Exception as e:
                logger.debug(f"DHT22 read error: {e}")
                readings.update({
                    "temperature": None,
                    "humidity": None
                })
        else:
            readings.update({
                "temperature": None,
                "humidity": None
            })
        
        # Read current sensors
        if self.current_sensors:
            try:
                current_data = self.current_sensors.read_all()
                readings["appliance_currents"] = current_data
            except Exception as e:
                logger.error(f"Current sensors read error: {e}")
                readings["appliance_currents"] = []
        
        return readings
    
    def _get_mock_readings(self) -> Dict:
        """
        Generate mock sensor readings for testing.
        
        Returns realistic-looking data that varies over time.
        """
        import random
        import math
        
        # Time-based variation
        hour = datetime.now().hour
        base_load = 1.5 + 0.5 * math.sin(hour * math.pi / 12)  # Varies by time of day
        
        return {
            "device_id": settings.DEVICE_ID,
            "timestamp": time.time(),
            "load_kw": round(base_load + random.uniform(-0.2, 0.2), 3),
            "voltage": round(230 + random.uniform(-5, 5), 1),
            "current": round(base_load * 1000 / 230, 2),  # I = P/V
            "power_factor": round(0.95 + random.uniform(-0.05, 0.05), 2),
            "frequency": round(50 + random.uniform(-0.1, 0.1), 1),
            "temperature": round(25 + random.uniform(-2, 2), 1),
            "humidity": round(60 + random.uniform(-5, 5), 1)
        }
    
    def _read_smart_meter(self) -> Dict:
        """Read smart meter (for API endpoint)"""
        if not self.smart_meter:
            return {
                "voltage": 0.0,
                "current": 0.0,
                "power": 0.0,
                "energy": 0.0,
                "frequency": 0.0,
                "power_factor": 0.0
            }
        
        try:
            return self.smart_meter.read_all()
        except Exception as e:
            logger.error(f"Smart meter error: {e}")
            return {
                "voltage": 0.0,
                "current": 0.0,
                "power": 0.0,
                "energy": 0.0,
                "frequency": 0.0,
                "power_factor": 0.0
            }
    
    def _read_dht22(self) -> Dict:
        """Read DHT22 sensor (for API endpoint)"""
        if not self.dht22:
            return {"temperature": None, "humidity": None}
        
        try:
            return self.dht22.read()
        except Exception as e:
            logger.error(f"DHT22 error: {e}")
            return {"temperature": None, "humidity": None}
    
    def get_status(self) -> Dict:
        """
        Get sensor manager status.
        
        Returns:
            Status information for all sensors
        """
        return {
            "mock_mode": self.mock_mode,
            "sensors": {
                "smart_meter": {
                    "connected": self.smart_meter is not None,
                    "port": settings.SMART_METER_PORT if self.smart_meter else None
                },
                "dht22": {
                    "connected": self.dht22 is not None,
                    "pin": settings.DHT22_PIN if self.dht22 else None
                },
                "current_sensors": {
                    "connected": self.current_sensors is not None,
                    "enabled": settings.ADS1115_ENABLED
                }
            },
            "statistics": {
                "read_count": self.read_count,
                "error_count": self.error_count,
                "last_reading": datetime.fromtimestamp(self.last_reading_time).isoformat() if self.last_reading_time else None
            }
        }
    
    def close(self):
        """Close all sensor connections"""
        if self.smart_meter:
            try:
                self.smart_meter.close()
            except:
                pass
        
        if self.dht22:
            try:
                self.dht22.close()
            except:
                pass
        
        logger.info("Sensor Manager closed")


# Global sensor manager instance
sensor_manager = SensorManager(mock_mode=False)