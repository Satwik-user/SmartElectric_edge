"""Tests for MQTT Service."""

from unittest.mock import MagicMock, patch

import pytest

from app.services import mqtt_service


class TestMQTTService:
    """Test MQTT service functions."""

    def test_validate_appliance_name_valid(self):
        """Should accept valid appliance names."""
        assert mqtt_service.validate_appliance_name("light") == "light"
        assert mqtt_service.validate_appliance_name("TV") == "tv"
        assert mqtt_service.validate_appliance_name(" Fridge ") == "fridge"

    def test_validate_appliance_name_invalid(self):
        """Should raise error for invalid names."""
        with pytest.raises(Exception):
            mqtt_service.validate_appliance_name("microwave")

    def test_get_mqtt_status(self):
        """Should return MQTT connection status."""
        status = mqtt_service.get_mqtt_status()
        assert "connected" in status
        assert "broker_host" in status
        assert "broker_port" in status
