"""Tests for Sensor API endpoints."""

import pytest


class TestSensorsAPI:
    """Test sensor data endpoints."""

    def test_get_latest_no_data(self, client):
        """Should return 404 when no sensor data exists."""
        response = client.get("/api/v1/sensors/latest")
        assert response.status_code == 404

    def test_get_latest_with_data(self, client, seed_sensor_data):
        """Should return the most recent sensor reading."""
        response = client.get("/api/v1/sensors/latest")
        assert response.status_code == 200
        data = response.json()
        assert "total_power" in data
        assert "voltage" in data
        assert "temperature" in data
        assert data["voltage"] == 230.0

    def test_get_sensor_history(self, client, seed_sensor_data):
        """Should return historical sensor readings."""
        response = client.get("/api/v1/sensors/history?hours=24&limit=100")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) == 10

    def test_get_sensor_history_with_limit(self, client, seed_sensor_data):
        """Should respect the limit parameter."""
        response = client.get("/api/v1/sensors/history?hours=24&limit=5")
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 5

    def test_get_sensor_statistics(self, client, seed_sensor_data):
        """Should return statistics for sensor readings."""
        response = client.get("/api/v1/sensors/statistics?hours=24")
        assert response.status_code == 200
        data = response.json()
        assert "avg_power" in data
        assert "max_power" in data
        assert "min_power" in data
        assert "total_energy_kwh" in data
        assert "estimated_cost" in data
