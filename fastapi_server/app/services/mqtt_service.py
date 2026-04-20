"""
MQTT Service Module

High-level service for MQTT operations.
Wraps the MQTT client with business logic and database logging.
"""

import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.config import settings
from app.core.exceptions import InvalidApplianceError, MQTTPublishError
from app.core.mqtt_client import mqtt_manager
from app.services import database_service

logger = logging.getLogger(__name__)


def validate_appliance_name(name: str) -> str:
    """Validate and normalize appliance name."""
    name = name.lower().strip()
    if name not in settings.APPLIANCE_NAMES:
        raise InvalidApplianceError(name)
    return name


def control_relay(
    db: Session,
    relay_name: str,
    state: bool,
    source: str = "api",
) -> dict:
    """
    Control a single relay via MQTT and log the event.

    Args:
        db: Database session
        relay_name: Appliance name (light, tv, fridge, fan)
        state: True=ON, False=OFF
        source: Command origin (api, dashboard, automation)

    Returns:
        Dict with operation result
    """
    relay_name = validate_appliance_name(relay_name)
    state_label = "ON" if state else "OFF"

    logger.info(f"Control relay: {relay_name} → {state_label} (source={source})")

    # Publish MQTT command to ESP32
    mqtt_success = mqtt_manager.publish_relay_command(relay_name, state)

    if not mqtt_success:
        logger.error(f"MQTT publish failed for {relay_name}")
        raise MQTTPublishError(
            f"Failed to send command to {relay_name}. MQTT broker may be offline."
        )

    # Log event in database
    event = database_service.log_relay_event(
        db=db,
        relay_name=relay_name,
        state=1 if state else 0,
        source=source,
    )

    return {
        "success": True,
        "relay_name": relay_name,
        "requested_state": state_label,
        "message": f"{relay_name.title()} turned {state_label}",
        "mqtt_published": mqtt_success,
        "timestamp": event.timestamp or datetime.utcnow(),
    }


def control_all_relays(
    db: Session,
    state: bool,
    source: str = "api",
) -> dict:
    """
    Control all relays at once.

    Args:
        db: Database session
        state: True=ON all, False=OFF all
        source: Command origin

    Returns:
        Dict with results for each relay
    """
    state_label = "ON" if state else "OFF"
    logger.info(f"Control ALL relays → {state_label} (source={source})")

    # Publish "all" command
    mqtt_success = mqtt_manager.publish_all_relays(state)

    if not mqtt_success:
        raise MQTTPublishError(
            "Failed to send control-all command. MQTT broker may be offline."
        )

    # Log individual events for each relay
    results = {}
    for name in settings.APPLIANCE_NAMES:
        event = database_service.log_relay_event(
            db=db,
            relay_name=name,
            state=1 if state else 0,
            source=source,
        )
        results[name] = {
            "state": state_label,
            "logged": True,
        }

    return {
        "success": True,
        "requested_state": state_label,
        "message": f"All relays turned {state_label}",
        "mqtt_published": mqtt_success,
        "results": results,
        "timestamp": datetime.utcnow(),
    }


def get_mqtt_status() -> dict:
    """Get MQTT connection status."""
    return {
        "connected": mqtt_manager.is_connected,
        "broker_host": settings.MQTT_BROKER_HOST,
        "broker_port": settings.MQTT_BROKER_PORT,
        "client_id": settings.MQTT_CLIENT_ID,
    }
