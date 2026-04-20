"""Tests for Dashboard API endpoints."""

import pytest


class TestDashboardAPI:
    """Test dashboard data endpoints."""

    def test_get_dashboard_stats_empty(self, client):
        """Should return default values when no data exists."""
        response = client.get("/api/v1/dashboard/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["current_power"] == 0.0
        assert data["device_online"] is False

    def test_get_dashboard_stats_with_data(
        self,
        client,
        seed_sensor_data,
        seed_appliance_data,
        seed_relay_events,
        seed_device_status,
    ):
        """Should return aggregated dashboard statistics."""
        response = client.get("/api/v1/dashboard/stats")
        assert response.status_code == 200
        data = response.json()
        assert data["current_power"] > 0
        assert data["current_voltage"] == 230.0
        assert "relay_states" in data
        assert "appliances" in data
        assert data["device_online"] is True

    def test_get_realtime_data(self, client, seed_sensor_data, seed_appliance_data):
        """Should return real-time data snapshot."""
        response = client.get("/api/v1/dashboard/realtime")
        assert response.status_code == 200
        data = response.json()
        assert "power" in data
        assert "voltage" in data
        assert "appliances" in data
        assert "timestamp" in data
