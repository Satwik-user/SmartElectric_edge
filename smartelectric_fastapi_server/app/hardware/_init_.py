"""
SmartElectric Hardware Interface Package

Hardware drivers for Jetson Nano sensors and actuators:
- Sensor Manager: Unified interface for all sensors
- Smart Meter: PZEM-004T (RS485/ModBus)
- Current Sensors: SCT-013 via ADS1115 ADC
- DHT22: Temperature & Humidity sensor
- Relay Controller: GPIO-based relay control

All drivers include error handling and fallback modes for development/testing.
"""

from app.hardware.sensor_manager import SensorManager, sensor_manager
from app.hardware.smart_meter import PZEM004T
from app.hardware.current_sensor import CurrentSensorArray
from app.hardware.dht22_sensor import DHT22Sensor
from app.hardware.relay_controller import RelayController, relay_controller

__all__ = [
    "SensorManager",
    "sensor_manager",
    "PZEM004T",
    "CurrentSensorArray",
    "DHT22Sensor",
    "RelayController",
    "relay_controller"
]