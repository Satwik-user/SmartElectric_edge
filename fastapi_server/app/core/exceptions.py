"""
Custom Exception Classes

Defines application-specific exceptions for consistent error handling.
"""

from fastapi import HTTPException, status


class DeviceOfflineError(HTTPException):
    """Raised when ESP32 device is not connected."""

    def __init__(self):
        super().__init__(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ESP32 device is offline. Cannot send control commands.",
        )


class MQTTPublishError(HTTPException):
    """Raised when MQTT publish fails."""

    def __init__(self, detail: str = "Failed to publish MQTT command"):
        super().__init__(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=detail,
        )


class InvalidApplianceError(HTTPException):
    """Raised when an invalid appliance name is provided."""

    def __init__(self, name: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Appliance '{name}' not found. Valid: light, tv, fridge, fan",
        )


class NoDataError(HTTPException):
    """Raised when no data is available."""

    def __init__(self, detail: str = "No data available"):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=detail,
        )


class DatabaseError(HTTPException):
    """Raised for database operation failures."""

    def __init__(self, detail: str = "Database operation failed"):
        super().__init__(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=detail,
        )
