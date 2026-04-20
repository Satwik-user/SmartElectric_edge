"""
SQLAlchemy ORM Models

Defines the database schema that mirrors the SQLite tables
created and populated by the MQTT Worker.

Tables:
- sensor_readings:    Overall sensor data (voltage, total power, temp, humidity)
- appliance_readings: Per-appliance data (light, tv, fridge, fan)
- relay_events:       Relay control history (who turned what on/off)
- device_status:      ESP32 connection status
"""

from sqlalchemy import Column, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.sql import func

from app.core.database import Base


class SensorReading(Base):
    """
    Overall sensor readings from ESP32.
    Populated by MQTT Worker from: smartelectric/sensors/power
    """

    __tablename__ = "sensor_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=func.now(), index=True)
    voltage = Column(Float)
    total_current = Column(Float)
    total_power = Column(Float)
    temperature = Column(Float)
    humidity = Column(Float)
    motion_detected = Column(Integer, default=0)
    raw_json = Column(Text, nullable=True)

    __table_args__ = (Index("idx_sensor_timestamp", timestamp.desc()),)

    def __repr__(self):
        return (
            f"<SensorReading(id={self.id}, power={self.total_power}W, "
            f"temp={self.temperature}°C, ts={self.timestamp})>"
        )


class ApplianceReading(Base):
    """
    Per-appliance readings.
    Populated by MQTT Worker - one row per appliance per reading cycle.
    appliance_name: light, tv, fridge, fan
    """

    __tablename__ = "appliance_readings"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=func.now(), index=True)
    appliance_name = Column(String(50), nullable=False, index=True)
    current = Column(Float)
    power = Column(Float)
    state = Column(Integer, default=0)  # 0=OFF, 1=ON

    __table_args__ = (
        Index("idx_appliance_timestamp", timestamp.desc(), "appliance_name"),
    )

    def __repr__(self):
        return (
            f"<ApplianceReading(id={self.id}, name={self.appliance_name}, "
            f"power={self.power}W, state={'ON' if self.state else 'OFF'})>"
        )


class RelayEvent(Base):
    """
    Relay control event log.
    Records every ON/OFF action with source attribution.
    source: esp32, api, mqtt, automation, dashboard
    """

    __tablename__ = "relay_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=func.now(), index=True)
    relay_name = Column(String(50), nullable=False)
    state = Column(Integer, nullable=False)  # 0=OFF, 1=ON
    source = Column(String(50), default="esp32")

    __table_args__ = (Index("idx_relay_timestamp", timestamp.desc()),)

    def __repr__(self):
        return (
            f"<RelayEvent(id={self.id}, relay={self.relay_name}, "
            f"state={'ON' if self.state else 'OFF'}, source={self.source})>"
        )


class DeviceStatus(Base):
    """
    ESP32 device connection status log.
    Populated by MQTT Worker from: smartelectric/status/online
    """

    __tablename__ = "device_status"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=func.now(), index=True)
    status = Column(String(20), nullable=False)  # connected, disconnected
    ip_address = Column(String(50), nullable=True)
    uptime = Column(Integer, nullable=True)  # seconds

    def __repr__(self):
        return (
            f"<DeviceStatus(id={self.id}, status={self.status}, "
            f"ip={self.ip_address})>"
        )
