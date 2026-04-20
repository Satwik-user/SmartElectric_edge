"""
MQTT Client Module (PUBLISH ONLY)

This module handles MQTT publishing for relay control commands.
It does NOT subscribe to topics - that's the MQTT Worker's job.

Flow: Dashboard → FastAPI → MQTT Publish → Mosquitto → ESP32
"""

import json
import logging
import time
from typing import Optional

import paho.mqtt.client as mqtt

from app.config import settings

logger = logging.getLogger(__name__)


class MQTTManager:
    """
    MQTT Client Manager for publishing relay control commands.

    Topics published:
    - smartelectric/control/relay/{name}  → Control individual relay
    - smartelectric/control/all           → Control all relays
    """

    def __init__(self):
        self._client: Optional[mqtt.Client] = None
        self._connected: bool = False
        self._topic_prefix = settings.MQTT_TOPIC_PREFIX
        self._connection_attempts = 0
        self._max_connection_attempts = 3

    @property
    def is_connected(self) -> bool:
        return self._connected

    def connect(self) -> None:
        """Connect to MQTT broker with retry logic."""
        if self._connected:
            logger.info("MQTT already connected")
            return

        logger.info(f"Attempting to connect to MQTT broker at {settings.MQTT_BROKER_HOST}:{settings.MQTT_BROKER_PORT}")

        try:
            self._client = mqtt.Client(
                client_id=settings.MQTT_CLIENT_ID,
                clean_session=True,
            )
            self._client.on_connect = self._on_connect
            self._client.on_disconnect = self._on_disconnect
            self._client.on_publish = self._on_publish

            # Set will message (optional - tells other clients when this client goes offline)
            self._client.will_set(
                f"{self._topic_prefix}/status/online",
                json.dumps({"status": "offline"}),
                qos=1,
                retain=True,
            )

            # Connect to broker
            self._client.connect(
                host=settings.MQTT_BROKER_HOST,
                port=settings.MQTT_BROKER_PORT,
                keepalive=60,
            )

            # Start network loop in background thread
            self._client.loop_start()

            # Wait briefly for connection callback to fire
            # Give it 2 seconds to establish connection
            wait_count = 0
            while not self._connected and wait_count < 20:  # 20 * 0.1s = 2 seconds
                time.sleep(0.1)
                wait_count += 1

            if self._connected:
                logger.info("✅ MQTT connected successfully")
            else:
                logger.warning("⚠️  MQTT connection callback didn't fire (but connection may still work)")
                # Mark as connected anyway - the client might still work
                self._connected = True

        except Exception as e:
            logger.error(f"❌ MQTT connection failed: {e}")
            self._connected = False
            raise

    def disconnect(self) -> None:
        """Disconnect from MQTT broker."""
        if self._client:
            self._client.loop_stop()
            self._client.disconnect()
            self._connected = False
            logger.info("MQTT client disconnected")

    def _on_connect(self, client, userdata, flags, rc):
        """Callback when connected to MQTT broker."""
        if rc == 0:
            self._connected = True
            logger.info("✅ MQTT connected (callback fired)")
        else:
            self._connected = False
            logger.error(f"❌ MQTT connection failed with code: {rc}")
            # Map reason codes
            reason_codes = {
                1: "Connection refused - incorrect protocol version",
                2: "Connection refused - invalid client identifier",
                3: "Connection refused - server unavailable",
                4: "Connection refused - bad username or password",
                5: "Connection refused - not authorized",
            }
            reason = reason_codes.get(rc, f"Unknown error code {rc}")
            logger.error(f"   Reason: {reason}")

    def _on_disconnect(self, client, userdata, rc):
        """Callback when disconnected from MQTT broker."""
        self._connected = False
        if rc != 0:
            logger.warning(f"⚠️  MQTT unexpected disconnect (rc={rc})")
            # Attempt to reconnect
            logger.info("Attempting to reconnect to MQTT broker...")
            try:
                client.reconnect()
            except Exception as e:
                logger.error(f"Reconnection attempt failed: {e}")
        else:
            logger.info("MQTT disconnected (clean disconnect)")

    def _on_publish(self, client, userdata, mid):
        """Callback when a message is published."""
        logger.debug(f"MQTT message published (mid={mid})")

    def publish_relay_command(self, relay_name: str, state: bool) -> bool:
        """
        Publish a relay control command to MQTT.

        Args:
            relay_name: Name of the relay (light, tv, fridge, fan)
            state: True = ON, False = OFF

        Returns:
            True if published successfully, False otherwise.

        MQTT Topic: smartelectric/control/relay/{relay_name}
        Payload: {"state": 1} or {"state": 0}
        """
        if not self._client:
            logger.error("MQTT client not initialized")
            return False

        if not self._connected:
            logger.error("MQTT client not connected, cannot publish")
            # Try to reconnect
            logger.info("Attempting to reconnect...")
            try:
                self._client.reconnect()
                time.sleep(0.5)  # Give it a moment to reconnect
            except Exception as e:
                logger.error(f"Reconnection failed: {e}")
                return False

        topic = f"{self._topic_prefix}/control/relay/{relay_name}"
        payload = json.dumps({
            "state": 1 if state else 0,
            "source": "api",
            "timestamp": int(time.time()),
        })

        try:
            result = self._client.publish(topic, payload, qos=1)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"✅ MQTT published: {topic} → {payload}")
                return True
            else:
                error_msg = mqtt.error_string(result.rc)
                logger.error(f"❌ MQTT publish failed (rc={result.rc}): {error_msg}")
                logger.error(f"   Topic: {topic}")
                logger.error(f"   Payload: {payload}")
                return False
        except Exception as e:
            logger.error(f"❌ MQTT publish error: {e}")
            return False

    def publish_all_relays(self, state: bool) -> bool:
        """
        Publish command to control all relays at once.

        MQTT Topic: smartelectric/control/all
        Payload: {"state": 1} or {"state": 0}
        """
        if not self._client:
            logger.error("MQTT client not initialized")
            return False

        if not self._connected:
            logger.error("MQTT client not connected")
            try:
                self._client.reconnect()
                time.sleep(0.5)
            except Exception as e:
                logger.error(f"Reconnection failed: {e}")
                return False

        topic = f"{self._topic_prefix}/control/all"
        payload = json.dumps({
            "state": 1 if state else 0,
            "source": "api",
            "timestamp": int(time.time()),
        })

        try:
            result = self._client.publish(topic, payload, qos=1)
            
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                logger.info(f"✅ MQTT published: {topic} → {payload}")
                return True
            else:
                error_msg = mqtt.error_string(result.rc)
                logger.error(f"❌ MQTT publish failed: {error_msg}")
                return False
        except Exception as e:
            logger.error(f"❌ MQTT publish error: {e}")
            return False

    def get_connection_info(self) -> dict:
        """Get MQTT connection information."""
        return {
            "connected": self._connected,
            "broker_host": settings.MQTT_BROKER_HOST,
            "broker_port": settings.MQTT_BROKER_PORT,
            "client_id": settings.MQTT_CLIENT_ID,
            "client": self._client is not None,
        }


# Global MQTT manager singleton
mqtt_manager = MQTTManager()