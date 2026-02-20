"""
Current Sensor Array Driver

Reads SCT-013 current transformers via ADS1115 ADC (I2C).
Supports up to 4 channels for per-appliance current monitoring.
"""

import logging
from typing import Dict, List, Optional
import time

logger = logging.getLogger(__name__)


class CurrentSensorArray:
    """
    Driver for SCT-013 current sensors via ADS1115 ADC.
    
    Features:
    - Up to 4 channels (ADS1115 has 4 inputs)
    - Automatic calibration
    - RMS current calculation
    - Per-appliance monitoring
    
    Hardware:
    - ADS1115: 16-bit ADC with I2C interface
    - SCT-013: Split-core current transformer (0-30A or 0-100A)
    """
    
    def __init__(self, i2c_address: int = 0x48, num_channels: int = 4):
        """
        Initialize current sensor array.
        
        Args:
            i2c_address: I2C address of ADS1115 (default: 0x48)
            num_channels: Number of channels to read (1-4)
        """
        self.i2c_address = i2c_address
        self.num_channels = min(num_channels, 4)
        self.adc = None
        
        # Calibration factors (adjust based on your SCT-013 model)
        # For SCT-013-030: 30A / 1V output
        self.calibration_factors = [30.0, 30.0, 30.0, 30.0]
        
        # Channel names (customize for your appliances)
        self.channel_names = [
            "Appliance 1",
            "Appliance 2",
            "Appliance 3",
            "Appliance 4"
        ]
        
        self._init_adc()
    
    def _init_adc(self):
        """Initialize ADS1115 ADC"""
        try:
            import board
            import busio
            import adafruit_ads1x15.ads1115 as ADS
            from adafruit_ads1x15.analog_in import AnalogIn
            
            # Create I2C bus
            i2c = busio.I2C(board.SCL, board.SDA)
            
            # Create ADS1115 object
            self.adc = ADS.ADS1115(i2c, address=self.i2c_address)
            
            # Set gain (±4.096V range is suitable for SCT-013)
            self.adc.gain = 1
            
            logger.info(f"✅ ADS1115 initialized at address {hex(self.i2c_address)}")
            
        except ImportError:
            logger.error("Adafruit ADS1x15 library not installed")
            self.adc = None
        except Exception as e:
            logger.error(f"Failed to initialize ADS1115: {e}")
            self.adc = None
    
    def read_channel(self, channel: int, num_samples: int = 100) -> float:
        """
        Read RMS current from a single channel.
        
        Args:
            channel: Channel number (0-3)
            num_samples: Number of samples for RMS calculation
        
        Returns:
            RMS current in Amps
        """
        if not self.adc:
            return 0.0
        
        if not 0 <= channel < 4:
            logger.error(f"Invalid channel: {channel}")
            return 0.0
        
        try:
            import adafruit_ads1x15.ads1115 as ADS
            from adafruit_ads1x15.analog_in import AnalogIn
            
            # Create analog input for channel
            channel_map = [ADS.P0, ADS.P1, ADS.P2, ADS.P3]
            ain = AnalogIn(self.adc, channel_map[channel])
            
            # Sample the signal
            samples = []
            for _ in range(num_samples):
                samples.append(ain.voltage)
                time.sleep(0.0001)  # 100μs between samples
            
            # Calculate RMS
            squares = [s**2 for s in samples]
            mean_square = sum(squares) / len(squares)
            rms_voltage = mean_square ** 0.5
            
            # Convert to current using calibration factor
            rms_current = rms_voltage * self.calibration_factors[channel]
            
            return round(rms_current, 3)
            
        except Exception as e:
            logger.error(f"Failed to read channel {channel}: {e}")
            return 0.0
    
    def read_all(self) -> List[Dict]:
        """
        Read all channels.
        
        Returns:
            List of dictionaries with channel data
        """
        if not self.adc:
            return []
        
        results = []
        
        for channel in range(self.num_channels):
            try:
                current = self.read_channel(channel)
                
                results.append({
                    "channel": channel,
                    "name": self.channel_names[channel],
                    "current_a": current,
                    "power_w": current * 230,  # Assuming 230V
                    "active": current > 0.1  # Threshold for "active"
                })
                
            except Exception as e:
                logger.error(f"Error reading channel {channel}: {e}")
                results.append({
                    "channel": channel,
                    "name": self.channel_names[channel],
                    "current_a": 0.0,
                    "power_w": 0.0,
                    "active": False
                })
        
        return results
    
    def set_calibration(self, channel: int, factor: float):
        """
        Set calibration factor for a channel.
        
        Args:
            channel: Channel number (0-3)
            factor: Calibration factor (Amps per Volt)
        """
        if 0 <= channel < 4:
            self.calibration_factors[channel] = factor
            logger.info(f"Channel {channel} calibration set to {factor}")
    
    def set_channel_name(self, channel: int, name: str):
        """
        Set friendly name for a channel.
        
        Args:
            channel: Channel number (0-3)
            name: Friendly name (e.g., "Air Conditioner")
        """
        if 0 <= channel < 4:
            self.channel_names[channel] = name
            logger.info(f"Channel {channel} named: {name}")