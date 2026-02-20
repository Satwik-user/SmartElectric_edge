"""
DHT22 Temperature & Humidity Sensor Driver

Reads temperature and humidity via GPIO on Jetson Nano.
"""

import logging
from typing import Dict, Optional
import time

logger = logging.getLogger(__name__)


class DHT22Sensor:
    """
    Driver for DHT22 (AM2302) temperature & humidity sensor.
    
    Specifications:
    - Temperature: -40 to 80°C (±0.5°C accuracy)
    - Humidity: 0 to 100% RH (±2% accuracy)
    - Single-wire digital interface
    - 2 second sampling period
    """
    
    def __init__(self, pin: int):
        """
        Initialize DHT22 sensor.
        
        Args:
            pin: GPIO pin number (BCM numbering)
        """
        self.pin = pin
        self.device = None
        self.last_read_time = 0
        self.min_read_interval = 2.0  # Minimum 2 seconds between reads
        
        self._connect()
    
    def _connect(self):
        """Initialize DHT22 sensor"""
        try:
            import board
            import adafruit_dht
            
            # Map pin number to board pin object
            pin_map = {
                4: board.D4,
                17: board.D17,
                18: board.D18,
                22: board.D22,
                23: board.D23,
                24: board.D24,
                25: board.D25,
                27: board.D27
            }
            
            if self.pin not in pin_map:
                raise ValueError(f"Pin {self.pin} not supported. Use: {list(pin_map.keys())}")
            
            pin_obj = pin_map[self.pin]
            
            # Initialize DHT22
            self.device = adafruit_dht.DHT22(pin_obj, use_pulseio=False)
            
            logger.info(f"✅ DHT22 initialized on GPIO pin {self.pin}")
            
        except ImportError:
            logger.error("Adafruit DHT library not installed")
            self.device = None
        except Exception as e:
            logger.error(f"Failed to initialize DHT22: {e}")
            self.device = None
            raise
    
    def read(self) -> Dict[str, Optional[float]]:
        """
        Read temperature and humidity.
        
        Returns:
            Dictionary with temperature (°C) and humidity (%)
        
        Note: DHT22 can only be read every 2 seconds.
        """
        if not self.device:
            return {"temperature": None, "humidity": None}
        
        # Check if enough time has passed since last read
        current_time = time.time()
        time_since_last_read = current_time - self.last_read_time
        
        if time_since_last_read < self.min_read_interval:
            logger.debug(f"Too soon to read DHT22 (wait {self.min_read_interval - time_since_last_read:.1f}s)")
            return {"temperature": None, "humidity": None}
        
        try:
            temperature = self.device.temperature
            humidity = self.device.humidity
            
            self.last_read_time = current_time
            
            return {
                "temperature": round(temperature, 1) if temperature is not None else None,
                "humidity": round(humidity, 1) if humidity is not None else None
            }
            
        except RuntimeError as e:
            # DHT22 often has transient read errors
            logger.debug(f"DHT22 read error (will retry): {e}")
            return {"temperature": None, "humidity": None}
            
        except Exception as e:
            logger.error(f"DHT22 error: {e}")
            return {"temperature": None, "humidity": None}
    
    def read_temperature(self) -> Optional[float]:
        """Read temperature only"""
        data = self.read()
        return data.get("temperature")
    
    def read_humidity(self) -> Optional[float]:
        """Read humidity only"""
        data = self.read()
        return data.get("humidity")
    
    def close(self):
        """Cleanup sensor"""
        if self.device:
            try:
                self.device.exit()
                logger.info("DHT22 closed")
            except:
                pass
    
    def __del__(self):
        """Cleanup on object destruction"""
        self.close()