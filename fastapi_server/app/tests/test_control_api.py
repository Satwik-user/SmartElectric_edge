"""Tests for Relay Control API endpoints."""

from unittest.mock import patch

import pytest


class TestControlAPI:
    """Test relay control endpoints."""

    def test_get_relay_status(self, client, seed_relay_events):
        """Should return current relay states."""
        response = client.get("/api/v1/control/relay/status")
        assert response.status_code == 200
        data = response.json()
        assert "relays" in data
        assert "light" in data["relays"]

    @patch("app.services.mqtt_service.mqtt_manager")
    def test_control_single_relay(self, mock_mqtt, client, seed_relay_events):
        """Should send MQTT command and log relay event."""
        mock_mqtt.is_connected = True
        mock_mqtt.publish_relay_command.return_value = True

        response = client.post(
            "/api/v1/control/relay/light",
            json={"state": True},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["relay_name"] == "light"
        assert data["requested_state"] == "ON"

    @patch("app.services.mqtt_service.mqtt_manager")
    def test_control_invalid_relay(self, mock_mqtt, client):
        """Should return 404 for invalid appliance name."""
        response = client.post(
            "/api/v1/control/relay/microwave",
            json={"state": True},
        )
        assert response.status_code == 404

    @patch("app.services.mqtt_service.mqtt_manager")
    def test_control_all_relays(self, mock_mqtt, client, seed_relay_events):
        """Should send MQTT command to all relays."""
        mock_mqtt.is_connected = True
        mock_mqtt.publish_all_relays.return_value = True

        response = client.post(
            "/api/v1/control/relay/all",
            json={"state": False},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["requested_state"] == "OFF"

    def test_get_relay_history(self, client, seed_relay_events):
        """Should return relay control history."""
        response = client.get("/api/v1/control/relay/light/history?limit=10")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
