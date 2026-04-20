"""
Integration Tests

Tests the full request lifecycle:
API endpoint → Service → Database → Response
"""

from unittest.mock import patch

import pytest


class TestIntegration:
    """End-to-end integration tests."""

    def test_full_dashboard_flow(
        self,
        client,
        seed_sensor_data,
        seed_appliance_data,
        seed_relay_events,
        seed_device_status,
    ):
        """Test the complete dashboard data flow."""
        # 1. Get dashboard stats
        resp = client.get("/api/v1/dashboard/stats")
        assert resp.status_code == 200
        stats = resp.json()
        assert stats["current_power"] > 0
        assert stats["device_online"] is True

        # 2. Get per-appliance data
        resp = client.get("/api/v1/appliances/all/current")
        assert resp.status_code == 200
        appliances = resp.json()
        assert appliances["total_power"] > 0

        # 3. Get analytics
        resp = client.get("/api/v1/analytics/power-statistics?hours=24")
        assert resp.status_code == 200
        analytics = resp.json()
        assert analytics["total_energy_kwh"] >= 0

        # 4. Get cost estimation
        resp = client.get("/api/v1/analytics/cost-estimation?hours=24")
        assert resp.status_code == 200
        cost = resp.json()
        assert "estimated_cost" in cost
        assert "per_appliance" in cost

    @patch("app.services.mqtt_service.mqtt_manager")
    def test_full_relay_control_flow(self, mock_mqtt, client, seed_relay_events):
        """Test the complete relay control flow."""
        mock_mqtt.is_connected = True
        mock_mqtt.publish_relay_command.return_value = True

        # 1. Check initial state
        resp = client.get("/api/v1/control/relay/status")
        assert resp.status_code == 200

        # 2. Turn off light
        resp = client.post(
            "/api/v1/control/relay/light",
            json={"state": False},
        )
        assert resp.status_code == 200
        assert resp.json()["success"] is True

        # 3. Verify event was logged
        resp = client.get("/api/v1/control/relay/light/history?limit=10")
        assert resp.status_code == 200
        history = resp.json()
        assert len(history) >= 1
        # Most recent event should be our OFF command
        assert history[0]["state"] == 0
        assert history[0]["source"] == "api"

    def test_health_check(self, client):
        """Test health endpoint."""
        resp = client.get("/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] in ["healthy", "degraded"]
        assert data["service"] == "SmartElectric API"

    def test_root_endpoint(self, client):
        """Test root endpoint."""
        resp = client.get("/")
        assert resp.status_code == 200
        data = resp.json()
        assert "service" in data
        assert "version" in data
        assert "docs" in data
