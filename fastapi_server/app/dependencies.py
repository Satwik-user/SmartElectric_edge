"""
FastAPI Dependency Injection Module

Provides shared dependencies for API routes:
- Database sessions
- MQTT client
- Authentication
"""

import logging
from typing import Generator, Optional

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.orm import Session

from app.config import settings
from app.core.database import SessionLocal
from app.core.mqtt_client import mqtt_manager

logger = logging.getLogger(__name__)


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency.
    Yields a SQLAlchemy session that auto-closes after request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_mqtt():
    """MQTT client dependency."""
    return mqtt_manager


async def verify_api_key(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
) -> bool:
    """
    Optional API key authentication.
    Only enforced when ENABLE_AUTH=true in config.
    """
    if not settings.ENABLE_AUTH:
        return True

    if x_api_key is None or x_api_key != settings.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return True
