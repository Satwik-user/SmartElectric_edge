"""Tests for Database Service."""

import pytest

from app.services import database_service


class TestDatabaseService:
    """Test database service functions."""

    def test_get_latest_reading_empty(self, db_session):
        """Should return None when no readings exist."""
        result = database_service.get_latest_sensor_reading(db_session)
        assert result is None

    def test_get_latest_reading(self, db_session, seed_sensor_data):
        """Should return the most recent reading."""
        result = database_service.get_latest_sensor_reading(db_session)
        assert result is not None
        assert result.voltage == 230.0

    def test_get_sensor_statistics(self, db_session, seed_sensor_data):
        """Should calculate statistics correctly."""
        stats = database_service.get_sensor_statistics(db_session, hours=24)
        assert stats["total_readings"] == 10
        assert stats["avg_power"] > 0
        assert stats["max_power"] >= stats["avg_power"]
        assert stats["min_power"] <= stats["avg_power"]

    def test_get_latest_appliance_states(self, db_session, seed_appliance_data):
        """Should return latest state for each appliance."""
        states = database_service.get_latest_appliance_states(db_session)
        assert "light" in states
        assert "tv" in states
        assert "fridge" in states
        assert "fan" in states
        assert states["light"]["state_label"] == "ON"
        assert states["fan"]["state_label"] == "OFF"

    def test_log_relay_event(self, db_session):
        """Should log a relay event."""
        event = database_service.log_relay_event(
            db_session, relay_name="light", state=1, source="test"
        )
        assert event.id is not None
        assert event.relay_name == "light"
        assert event.state == 1
        assert event.source == "test"

    def test_get_relay_status(self, db_session, seed_relay_events):
        """Should return latest relay states."""
        states = database_service.get_relay_status(db_session)
        assert states["light"] is True
        assert states["tv"] is True

    def test_is_device_online(self, db_session, seed_device_status):
        """Should return True when device recently reported."""
        online = database_service.is_device_online(db_session, timeout_seconds=60)
        assert online is True

    def test_is_device_offline_no_data(self, db_session):
        """Should return False when no device status exists."""
        online = database_service.is_device_online(db_session)
        assert online is False

    def test_get_database_row_counts(self, db_session, seed_sensor_data):
        """Should return row counts for all tables."""
        counts = database_service.get_database_row_counts(db_session)
        assert counts["sensor_readings"] == 10
        assert "appliance_readings" in counts
        assert "relay_events" in counts
