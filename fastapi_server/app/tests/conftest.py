"""
Pytest Fixtures

Provides test database, client, and mock data for all tests.
"""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.database import Base
from app.dependencies import get_db
from app.main import app
from app.models.database import (ApplianceReading, DeviceStatus, RelayEvent,
                                 SensorReading)

# In-memory SQLite for testing
TEST_DATABASE_URL = "sqlite:///./test_edge_iot.db"

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
)
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db_session():
    """Create a fresh database for each test."""
    Base.metadata.create_all(bind=engine)
    session = TestSessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)


@pytest.fixture(scope="function")
def client(db_session):
    """Create a test client with overridden database dependency."""

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def seed_sensor_data(db_session):
    """Seed database with sample sensor readings."""
    now = datetime.utcnow()
    readings = []
    for i in range(10):
        reading = SensorReading(
            timestamp=now - timedelta(minutes=i * 5),
            voltage=230.0,
            total_current=1.5 + (i * 0.1),
            total_power=345.0 + (i * 23),
            temperature=28.0 + (i * 0.5),
            humidity=65.0 - (i * 0.5),
            motion_detected=1 if i < 3 else 0,
        )
        readings.append(reading)

    db_session.add_all(readings)
    db_session.commit()
    return readings


@pytest.fixture
def seed_appliance_data(db_session):
    """Seed database with sample appliance readings."""
    now = datetime.utcnow()
    appliances_data = [
        ("light", 0.26, 60.0, 1),
        ("tv", 0.43, 100.0, 1),
        ("fridge", 0.65, 150.0, 1),
        ("fan", 0.33, 75.0, 0),
    ]

    readings = []
    for i in range(5):
        for name, current, power, state in appliances_data:
            reading = ApplianceReading(
                timestamp=now - timedelta(minutes=i * 5),
                appliance_name=name,
                current=current + (i * 0.01),
                power=power + (i * 2),
                state=state,
            )
            readings.append(reading)

    db_session.add_all(readings)
    db_session.commit()
    return readings


@pytest.fixture
def seed_relay_events(db_session):
    """Seed database with sample relay events."""
    now = datetime.utcnow()
    events = []
    for name in ["light", "tv", "fridge", "fan"]:
        event = RelayEvent(
            timestamp=now - timedelta(minutes=10),
            relay_name=name,
            state=1,
            source="api",
        )
        events.append(event)

    db_session.add_all(events)
    db_session.commit()
    return events


@pytest.fixture
def seed_device_status(db_session):
    """Seed database with device status."""
    status = DeviceStatus(
        timestamp=datetime.utcnow(),
        status="connected",
        ip_address="192.168.1.150",
        uptime=3600,
    )
    db_session.add(status)
    db_session.commit()
    return status
