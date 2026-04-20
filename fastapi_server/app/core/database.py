"""
SQLite Database Connection Module

Manages SQLAlchemy engine and session factory.
The database is shared with the MQTT Worker which WRITES data.
FastAPI primarily READS from the database and writes relay events.
"""

import logging
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import settings

logger = logging.getLogger(__name__)

# Resolve database path
db_path = os.path.abspath(settings.DATABASE_PATH)
db_dir = os.path.dirname(db_path)

# Ensure directory exists
if db_dir and not os.path.exists(db_dir):
    os.makedirs(db_dir, exist_ok=True)
    logger.info(f"Created database directory: {db_dir}")

DATABASE_URL = f"sqlite:///{db_path}"

# Create engine with SQLite-specific settings
engine = create_engine(
    DATABASE_URL,
    connect_args={
        "check_same_thread": False,  # Allow multi-thread access
        "timeout": 30,  # Wait up to 30s for locked DB
    },
    echo=settings.DEBUG and not settings.is_production,
    pool_pre_ping=True,
)


# Enable WAL mode for better concurrent read/write
@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.close()


# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Declarative base for ORM models
Base = declarative_base()


def init_db():
    """
    Initialize database tables.
    Creates all tables defined in models if they don't exist.
    Safe to call multiple times (idempotent).
    """
    from app.models.database import (ApplianceReading, DeviceStatus,
                                     RelayEvent, SensorReading)

    Base.metadata.create_all(bind=engine)
    logger.info(f"Database initialized at: {db_path}")


def get_db_session() -> sessionmaker:
    """Get a new database session."""
    return SessionLocal()
