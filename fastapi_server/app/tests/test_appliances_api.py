"""Tests for Appliance API endpoints."""

import pytest


class TestAppliancesAPI:
    """Test appliance data endpoints."""

    def test_get_all_appliances_current(self, client, seed_appliance_data):
        """Should return current state of all 4 appliances."""
        response = client.get("/api/v1/appliances/all/current")
        assert response.status_code == 200
        data = response.json()
        assert "appliances" in data
        assert "total_power" in data
        assert "light" in data["appliances"]
        assert "tv" in data["appliances"]
        assert "fridge" in data["appliances"]
        assert "fan" in data["appliances"]

    def test_get_appliance_history(self, client, seed_appliance_data):
        """Should return history for a specific appliance."""
        response = client.get("/api/v1/appliances/light/history?hours=24")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0
        assert data[0]["appliance_name"] == "light"

    def test_get_invalid_appliance_history(self, client):
        """Should return 404 for invalid appliance name."""
        response = client.get("/api/v1/appliances/microwave/history")
        assert response.status_code == 404

    def test_get_appliance_statistics(self, client, seed_appliance_data):
        """Should return statistics for a specific appliance."""
        response = client.get("/api/v1/appliances/fridge/statistics?hours=24")
        assert response.status_code == 200
        data = response.json()
        assert data["appliance_name"] == "fridge"
        assert "avg_power" in data
        assert "total_energy_kwh" in data
        assert "estimated_cost" in data
