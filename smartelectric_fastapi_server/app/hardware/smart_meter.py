"""
PZEM-004T Smart Meter Driver

ModBus RTU communication via RS485 for reading:
- Voltage (V)
- Current (A)
- Power (W)
- Energy (kWh)
- Frequency (Hz)
- Power Factor
"""

import serial
import struct
import logging
from typing import Dict, Optional
import time

logger = logging.getLogger(__name__)


class PZEM004T:
    """
    Driver for PZEM-004T AC energy meter.
    
    Communication: ModBus RTU over RS485
    Default address: 0xF8
    Baud rate: 9600
    Data bits: 8
    Stop bits: 1
    Parity: None
    """
    
    # ModBus function codes
    READ_HOLDING_REGISTERS = 0x04
    
    # Register addresses
    VOLTAGE_ADDR = 0x0000
    CURRENT_LOW_ADDR = 0x0001
    POWER_LOW_ADDR = 0x0003
    ENERGY_LOW_ADDR = 0x0005
    FREQUENCY_ADDR = 0x0007
    POWER_FACTOR_ADDR = 0x0008
    ALARM_STATUS_ADDR = 0x0009
    
    def __init__(self, port: str, baudrate: int = 9600, address: int = 0xF8):
        """
        Initialize PZEM-004T smart meter.
        
        Args:
            port: Serial port (e.g., '/dev/ttyUSB0')
            baudrate: Baud rate (default: 9600)
            address: ModBus device address (default: 0xF8)
        """
        self.port = port
        self.baudrate = baudrate
        self.address = address
        self.serial = None
        
        self._connect()
    
    def _connect(self):
        """Open serial connection"""
        try:
            self.serial = serial.Serial(
                port=self.port,
                baudrate=self.baudrate,
                bytesize=serial.EIGHTBITS,
                parity=serial.PARITY_NONE,
                stopbits=serial.STOPBITS_ONE,
                timeout=1
            )
            time.sleep(0.1)  # Allow port to stabilize
            logger.info(f"✅ PZEM-004T connected: {self.port}")
        except Exception as e:
            logger.error(f"Failed to connect to PZEM-004T: {e}")
            self.serial = None
            raise
    
    def _calculate_crc(self, data: bytes) -> int:
        """
        Calculate ModBus CRC16.
        
        Args:
            data: Data bytes
        
        Returns:
            CRC16 value
        """
        crc = 0xFFFF
        for byte in data:
            crc ^= byte
            for _ in range(8):
                if crc & 0x0001:
                    crc = (crc >> 1) ^ 0xA001
                else:
                    crc >>= 1
        return crc
    
    def _read_registers(self, start_addr: int, num_registers: int) -> Optional[bytes]:
        """
        Read holding registers via ModBus RTU.
        
        Args:
            start_addr: Starting register address
            num_registers: Number of registers to read
        
        Returns:
            Register data or None on error
        """
        if not self.serial or not self.serial.is_open:
            logger.error("Serial port not open")
            return None
        
        # Build ModBus request
        request = struct.pack(
            '>BBHH',
            self.address,
            self.READ_HOLDING_REGISTERS,
            start_addr,
            num_registers
        )
        
        # Add CRC
        crc = self._calculate_crc(request)
        request += struct.pack('<H', crc)
        
        try:
            # Clear buffer
            self.serial.reset_input_buffer()
            
            # Send request
            self.serial.write(request)
            time.sleep(0.1)  # Wait for response
            
            # Read response
            expected_bytes = 5 + (num_registers * 2)
            response = self.serial.read(expected_bytes)
            
            if len(response) != expected_bytes:
                logger.warning(f"Incomplete response: expected {expected_bytes}, got {len(response)}")
                return None
            
            # Verify CRC
            response_data = response[:-2]
            response_crc = struct.unpack('<H', response[-2:])[0]
            calculated_crc = self._calculate_crc(response_data)
            
            if response_crc != calculated_crc:
                logger.warning("CRC mismatch in response")
                return None
            
            # Check function code
            if response[1] != self.READ_HOLDING_REGISTERS:
                logger.warning(f"Unexpected function code: {response[1]}")
                return None
            
            # Extract data (skip address, function code, byte count)
            return response[3:-2]
            
        except Exception as e:
            logger.error(f"ModBus read error: {e}")
            return None
    
    def read_all(self) -> Dict[str, float]:
        """
        Read all parameters from PZEM-004T.
        
        Returns:
            Dictionary with voltage, current, power, energy, frequency, power_factor
        """
        data = self._read_registers(0x0000, 10)
        
        if data is None:
            logger.warning("Failed to read from PZEM-004T, returning zeros")
            return {
                "voltage": 0.0,
                "current": 0.0,
                "power": 0.0,
                "energy": 0.0,
                "frequency": 0.0,
                "power_factor": 0.0
            }
        
        try:
            # Parse data (each register is 2 bytes, big-endian)
            values = struct.unpack('>10H', data)
            
            # Extract and scale values according to PZEM-004T protocol
            voltage = values[0] / 10.0  # 0.1V resolution
            
            # Current is 32-bit (2 registers)
            current_raw = (values[2] << 16) | values[1]
            current = current_raw / 1000.0  # 0.001A resolution
            
            # Power is 32-bit (2 registers)
            power_raw = (values[4] << 16) | values[3]
            power = power_raw / 10.0  # 0.1W resolution
            
            # Energy is 32-bit (2 registers)
            energy_raw = (values[6] << 16) | values[5]
            energy = energy_raw / 1000.0  # Wh to kWh
            
            frequency = values[7] / 10.0  # 0.1Hz resolution
            power_factor = values[8] / 100.0  # 0.01 resolution
            
            return {
                "voltage": round(voltage, 1),
                "current": round(current, 3),
                "power": round(power, 1),
                "energy": round(energy, 3),
                "frequency": round(frequency, 1),
                "power_factor": round(power_factor, 2)
            }
            
        except Exception as e:
            logger.error(f"Failed to parse PZEM-004T data: {e}")
            return {
                "voltage": 0.0,
                "current": 0.0,
                "power": 0.0,
                "energy": 0.0,
                "frequency": 0.0,
                "power_factor": 0.0
            }
    
    def read_voltage(self) -> float:
        """Read voltage only"""
        data = self._read_registers(self.VOLTAGE_ADDR, 1)
        if data:
            value = struct.unpack('>H', data)[0]
            return value / 10.0
        return 0.0
    
    def read_current(self) -> float:
        """Read current only"""
        data = self._read_registers(self.CURRENT_LOW_ADDR, 2)
        if data:
            low, high = struct.unpack('>HH', data)
            current_raw = (high << 16) | low
            return current_raw / 1000.0
        return 0.0
    
    def read_power(self) -> float:
        """Read power only"""
        data = self._read_registers(self.POWER_LOW_ADDR, 2)
        if data:
            low, high = struct.unpack('>HH', data)
            power_raw = (high << 16) | low
            return power_raw / 10.0
        return 0.0
    
    def reset_energy(self) -> bool:
        """
        Reset energy counter.
        
        Returns:
            True if successful
        """
        try:
            # ModBus command to reset energy
            request = struct.pack('>BBH', self.address, 0x42, 0x0000)
            crc = self._calculate_crc(request)
            request += struct.pack('<H', crc)
            
            self.serial.write(request)
            time.sleep(0.1)
            
            response = self.serial.read(8)
            if len(response) == 8:
                logger.info("Energy counter reset")
                return True
            return False
            
        except Exception as e:
            logger.error(f"Failed to reset energy: {e}")
            return False
    
    def close(self):
        """Close serial connection"""
        if self.serial and self.serial.is_open:
            self.serial.close()
            logger.info("PZEM-004T disconnected")
    
    def __del__(self):
        """Cleanup on object destruction"""
        self.close()