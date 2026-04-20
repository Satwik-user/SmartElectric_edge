"""API v1 routes."""

from app.api.v1 import (admin, analytics, appliances, control, dashboard,
                        health, sensors)

__all__ = [
    "sensors",
    "appliances",
    "control",
    "dashboard",
    "analytics",
    "health",
    "admin",
]
