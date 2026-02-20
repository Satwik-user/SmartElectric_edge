"""
GPIO Relay Controller for Jetson Nano

Controls relay modules via GPIO for appliance switching.
"""

import logging
from typing import Dict, List, Optional
import time

logger = logging.getLogger(__name__)


class RelayController:
    """
    GPIO-based relay controller for Jetson Nano.
    
    Features:
    - Controls up to 8 relays
    - Individual relay control
    - Safety features (all-off on error)
    - State tracking
    - GPIO cleanup
    
    Hardware:
    - Relay module: 5V active-high or active-low
    - Connection: GPIO pins to relay inputs
    - Isolation: Optocoupler recommended
    """
    
    def __init__(self, relay_pins: List[int] = None, active_high: bool = True):
        """
        Initialize relay controller.
        
        Args:
            relay_pins: List of GPIO pins (BCM numbering)
            active_high: True if relay activates on HIGH, False if on LOW
        """
        from app.config import settings
        
        self.relay_pins = relay_pins or settings.RELAY_PINS
        self.active_high = active_high
        self.relay_states = {}
        self.gpio_initialized = False
        
        # Initialize GPIO
        self._setup_gpio()
        
        logger.info(f"✅ Relay Controller initialized ({len(self.relay_pins)} relays)")
    
    def _setup_gpio(self):
        """Setup GPIO pins for relay control"""
        try:
            import RPi.GPIO as GPIO
            
            # Set GPIO mode to BCM (Broadcom SOC channel numbering)
            GPIO.setmode(GPIO.BCM)
            
            # Disable warnings
            GPIO.setwarnings(False)
            
            # Setup each relay pin
            for pin in self.relay_pins:
                # Set as output, initially OFF
                initial_state = GPIO.LOW if self.active_high else GPIO.HIGH
                GPIO.setup(pin, GPIO.OUT, initial=initial_state)
                self.relay_states[pin] = False
                logger.info(f"✅ Relay on GPIO pin {pin} initialized (OFF)")
            
            self.gpio_initialized = True
            
        except ImportError:
            logger.error("RPi.GPIO library not installed")
            self.gpio_initialized = False
        except Exception as e:
            logger.error(f"GPIO setup error: {e}")
            self.gpio_initialized = False
            raise
    
    def turn_on(self, relay_id: int) -> bool:
        """
        Turn on relay.
        
        Args:
            relay_id: Relay index (0-based) or GPIO pin number
        
        Returns:
            True if successful
        """
        if not self.gpio_initialized:
            logger.error("GPIO not initialized")
            return False
        
        try:
            import RPi.GPIO as GPIO
            
            pin = self._get_pin(relay_id)
            state = GPIO.HIGH if self.active_high else GPIO.LOW
            GPIO.output(pin, state)
            self.relay_states[pin] = True
            
            logger.info(f"✅ Relay {relay_id} (pin {pin}) turned ON")
            return True
            
        except Exception as e:
            logger.error(f"Failed to turn on relay {relay_id}: {e}")
            return False
    
    def turn_off(self, relay_id: int) -> bool:
        """
        Turn off relay.
        
        Args:
            relay_id: Relay index or GPIO pin number
        
        Returns:
            True if successful
        """
        if not self.gpio_initialized:
            logger.error("GPIO not initialized")
            return False
        
        try:
            import RPi.GPIO as GPIO
            
            pin = self._get_pin(relay_id)
            state = GPIO.LOW if self.active_high else GPIO.HIGH
            GPIO.output(pin, state)
            self.relay_states[pin] = False
            
            logger.info(f"✅ Relay {relay_id} (pin {pin}) turned OFF")
            return True
            
        except Exception as e:
            logger.error(f"Failed to turn off relay {relay_id}: {e}")
            return False
    
    def toggle(self, relay_id: int) -> bool:
        """
        Toggle relay state.
        
        Args:
            relay_id: Relay index or GPIO pin number
        
        Returns:
            True if successful
        """
        pin = self._get_pin(relay_id)
        current_state = self.relay_states.get(pin, False)
        
        if current_state:
            return self.turn_off(relay_id)
        else:
            return self.turn_on(relay_id)
    
    def get_state(self, relay_id: int) -> bool:
        """
        Get relay state.
        
        Args:
            relay_id: Relay index or GPIO pin number
        
        Returns:
            True if ON, False if OFF
        """
        pin = self._get_pin(relay_id)
        return self.relay_states.get(pin, False)
    
    def get_all_states(self) -> Dict[int, bool]:
        """
        Get all relay states.
        
        Returns:
            Dictionary mapping relay index to state
        """
        return {
            i: self.relay_states.get(pin, False)
            for i, pin in enumerate(self.relay_pins)
        }
    
    def turn_all_off(self):
        """
        Emergency: Turn off all relays.
        
        Use for safety or shutdown.
        """
        logger.warning("🚨 Turning OFF all relays")
        
        for i in range(len(self.relay_pins)):
            self.turn_off(i)
        
        logger.info("All relays turned OFF")
    
    def turn_all_on(self):
        """Turn on all relays (use with caution!)"""
        logger.warning("⚠️  Turning ON all relays")
        
        for i in range(len(self.relay_pins)):
            self.turn_on(i)
        
        logger.info("All relays turned ON")
    
    def pulse(self, relay_id: int, duration: float = 0.5):
        """
        Pulse relay (turn on, wait, turn off).
        
        Args:
            relay_id: Relay index or GPIO pin number
            duration: Pulse duration in seconds
        """
        self.turn_on(relay_id)
        time.sleep(duration)
        self.turn_off(relay_id)
        logger.info(f"Relay {relay_id} pulsed for {duration}s")
    
    def _get_pin(self, relay_id: int) -> int:
        """
        Convert relay ID to GPIO pin number.
        
        Args:
            relay_id: Relay index (0-based) or GPIO pin number
        
        Returns:
            GPIO pin number
        
        Raises:
            ValueError: If relay_id is invalid
        """
        # If relay_id is in pin list, it's already a pin number
        if relay_id in self.relay_pins:
            return relay_id
        
        # Otherwise, treat as index
        if 0 <= relay_id < len(self.relay_pins):
            return self.relay_pins[relay_id]
        
        raise ValueError(f"Invalid relay ID: {relay_id}. Valid: 0-{len(self.relay_pins)-1} or pins {self.relay_pins}")
    
    def cleanup(self):
        """
        Cleanup GPIO and turn off all relays.
        
        IMPORTANT: Call this before program exit!
        """
        if not self.gpio_initialized:
            return
        
        try:
            import RPi.GPIO as GPIO
            
            # Turn off all relays before cleanup
            self.turn_all_off()
            
            # Cleanup GPIO
            GPIO.cleanup()
            
            logger.info("GPIO cleaned up")
            
        except Exception as e:
            logger.error(f"GPIO cleanup error: {e}")
    
    def __del__(self):
        """Cleanup on object destruction"""
        self.cleanup()


# Global relay controller instance
from app.config import settings
relay_controller = RelayController(relay_pins=settings.RELAY_PINS)