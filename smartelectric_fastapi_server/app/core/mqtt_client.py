"""
MQTT Client Connection - Edge Mode

MQTT client for Jetson Nano to connect to external MQTT broker.
Client mode only (not a broker).
"""

import logging
from typing import Optional, Callable
import json
from datetime import datetime

from app.config import settings

logger = logging.getLogger(__name__)


class MQTTClientEdge:
    """
    MQTT client for edge device (Jetson Nano).
    
    Features:
    - Connects to external MQTT broker
    - Publishes sensor data
    - Subscribes to control commands
    - Automatic reconnection
    - Lightweight for edge deployment
    
    Note: This is CLIENT mode, not broker mode.
    """
    
    def __init__(self):
        """Initialize MQTT client"""
        self.client = None
        self.connected = False
        self.enabled = settings.MQTT_ENABLED
        self.callbacks = {}
        
        if not self.enabled:
            logger.info("MQTT client disabled in configuration")
            return
        
        try:
            import paho.mqtt.client as mqtt
            
            client_id = f"{settings.DEVICE_ID}_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            self.client = mqtt.Client(client_id=client_id)
            
            # Set callbacks
            self.client.on_connect = self._on_connect
            self.client.on_disconnect = self._on_disconnect
            self.client.on_message = self._on_message
            
            logger.info("✅ MQTT client initialized")
            
        except ImportError:
            logger.warning("⚠️  paho-mqtt not installed. MQTT disabled.")
            self.enabled = False
        except Exception as e:
            logger.error(f"Failed to initialize MQTT client: {e}")
            self.enabled = False
    
    async def connect(
        self,
        broker: Optional[str] = None,
        port: Optional[int] = None,
        username: Optional[str] = None,
        password: Optional[str] = None
    ):
        """
        Connect to MQTT broker.
        
        Args:
            broker: MQTT broker address
            port: MQTT broker port
            username: Username for authentication
            password: Password for authentication
        """
        if not self.enabled:
            logger.info("MQTT disabled, skipping connection")
            return
        
        try:
            broker = broker or settings.MQTT_BROKER
            port = port or settings.MQTT_PORT
            username = username or settings.MQTT_USERNAME
            password = password or settings.MQTT_PASSWORD
            
            # Set credentials if provided
            if username and password:
                self.client.username_pw_set(username, password)
                logger.info("MQTT authentication configured")
            
            # Connect to broker
            logger.info(f"Connecting to MQTT broker: {broker}:{port}")
            self.client.connect(broker, port, keepalive=60)
            
            # Start network loop in background
            self.client.loop_start()
            
            logger.info("✅ MQTT client started")
            
        except Exception as e:
            logger.error(f"MQTT connection failed: {e}")
            self.enabled = False
    
    def _on_connect(self, client, userdata, flags, rc):
        """Callback when connected to broker"""
        if rc == 0:
            self.connected = True
            logger.info("✅ Connected to MQTT broker")
            
            # Resubscribe to topics
            for topic in self.callbacks.keys():
                client.subscribe(topic, qos=settings.MQTT_QOS)
                logger.info(f"Subscribed to: {topic}")
        else:
            self.connected = False
            error_messages = {
                1: "Connection refused - incorrect protocol version",
                2: "Connection refused - invalid client identifier",
                3: "Connection refused - server unavailable",
                4: "Connection refused - bad username or password",
                5: "Connection refused - not authorized"
            }
            logger.error(f"MQTT connection failed: {error_messages.get(rc, f'Unknown error {rc}')}")
    
    def _on_disconnect(self, client, userdata, rc):
        """Callback when disconnected from broker"""
        self.connected = False
        if rc != 0:
            logger.warning(f"Unexpected MQTT disconnection. Code: {rc}")
        else:
            logger.info("MQTT disconnected")
    
    def _on_message(self, client, userdata, msg):
        """Callback when message received"""
        try:
            topic = msg.topic
            
            # Decode payload
            try:
                payload = json.loads(msg.payload.decode())
            except json.JSONDecodeError:
                payload = msg.payload.decode()
            
            logger.debug(f"MQTT message received: {topic}")
            
            # Find matching callback
            callback = self.callbacks.get(topic)
            
            if callback:
                # Execute callback
                import asyncio
                asyncio.create_task(callback(topic, payload))
            else:
                logger.debug(f"No callback registered for topic: {topic}")
                
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}", exc_info=True)
    
    async def subscribe(self, topic: str, callback: Callable):
        """
        Subscribe to MQTT topic.
        
        Args:
            topic: MQTT topic (supports wildcards)
            callback: Async callback function(topic, payload)
        """
        if not self.enabled:
            return
        
        self.callbacks[topic] = callback
        
        if self.client and self.connected:
            self.client.subscribe(topic, qos=settings.MQTT_QOS)
            logger.info(f"Subscribed to MQTT topic: {topic}")
    
    async def publish(
        self,
        topic: str,
        payload: any,
        qos: int = None,
        retain: bool = False
    ):
        """
        Publish message to MQTT topic.
        
        Args:
            topic: MQTT topic
            payload: Message payload (dict will be JSON serialized)
            qos: Quality of Service (0, 1, or 2)
            retain: Retain flag
        """
        if not self.enabled or not self.connected:
            logger.debug("MQTT not connected, skipping publish")
            return
        
        if qos is None:
            qos = settings.MQTT_QOS
        
        # Serialize payload
        if isinstance(payload, (dict, list)):
            payload_str = json.dumps(payload, default=str)
        else:
            payload_str = str(payload)
        
        try:
            result = self.client.publish(topic, payload_str, qos=qos, retain=retain)
            
            if result.rc == 0:
                logger.debug(f"Published to {topic}")
            else:
                logger.error(f"Publish failed to {topic}. Code: {result.rc}")
                
        except Exception as e:
            logger.error(f"Publish error: {e}")
    
    async def disconnect(self):
        """Disconnect from MQTT broker"""
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
            self.connected = False
            logger.info("MQTT client disconnected")
    
    def is_connected(self) -> bool:
        """Check if connected to broker"""
        return self.connected
    
    def get_stats(self) -> dict:
        """Get MQTT client statistics"""
        return {
            "enabled": self.enabled,
            "connected": self.connected,
            "broker": settings.MQTT_BROKER if self.enabled else None,
            "port": settings.MQTT_PORT if self.enabled else None,
            "subscriptions": list(self.callbacks.keys()),
            "device_id": settings.DEVICE_ID
        }


# Global MQTT client instance
mqtt_client = MQTTClientEdge()


# ============================================================================
# Message Handlers for Jetson Nano
# ============================================================================

async def setup_mqtt_handlers():
    """
    Set up MQTT message handlers for edge device.
    
    Subscribes to control commands from cloud or dashboard.
    """
    if not mqtt_client.enabled:
        return
    
    try:
        # Subscribe to control commands for this device
        control_topic = f"{settings.MQTT_TOPIC_CONTROL}/{settings.DEVICE_ID}"
        await mqtt_client.subscribe(control_topic, handle_control_command)
        logger.info(f"✅ Subscribed to control topic: {control_topic}")
        
    except Exception as e:
        logger.error(f"Failed to set up MQTT handlers: {e}")


async def handle_control_command(topic: str, payload: dict):
    """
    Handle control commands from MQTT.
    
    Commands:
    - relay_on: Turn on relay
    - relay_off: Turn off relay
    - relay_toggle: Toggle relay
    - system_reboot: Reboot Jetson
    
    Args:
        topic: MQTT topic
        payload: Command payload
    """
    try:
        logger.info(f"Control command received: {payload}")
        
        command = payload.get('command')
        
        if not command:
            logger.warning("No command in payload")
            return
        
        # Handle relay commands
        if command.startswith('relay_'):
            from app.hardware.relay_controller import relay_controller
            
            relay_id = payload.get('relay_id')
            if relay_id is None:
                logger.error("No relay_id in payload")
                return
            
            if command == 'relay_on':
                relay_controller.turn_on(relay_id)
            elif command == 'relay_off':
                relay_controller.turn_off(relay_id)
            elif command == 'relay_toggle':
                relay_controller.toggle(relay_id)
            
            logger.info(f"Relay command executed: {command} on relay {relay_id}")
        
        # Handle system commands
        elif command == 'system_reboot':
            logger.warning("🔄 System reboot requested via MQTT")
            # Implement reboot logic
        
        elif command == 'force_sync':
            logger.info("☁️ Force cloud sync requested via MQTT")
            from app.services.cloud_sync_service import cloud_sync_service
            await cloud_sync_service.force_sync()
        
        else:
            logger.warning(f"Unknown command: {command}")
        
    except Exception as e:
        logger.error(f"Error handling control command: {e}", exc_info=True)


async def publish_sensor_data(sensor_data: dict):
    """
    Publish sensor data to MQTT.
    
    Args:
        sensor_data: Sensor reading dictionary
    """
    if not mqtt_client.enabled or not mqtt_client.connected:
        return
    
    try:
        topic = f"{settings.MQTT_TOPIC_SENSORS}/{settings.DEVICE_ID}"
        await mqtt_client.publish(topic, sensor_data)
        logger.debug(f"Sensor data published to MQTT: {topic}")
    except Exception as e:
        logger.error(f"Failed to publish sensor data: {e}")


logger.info("MQTT client module loaded (Edge mode)")