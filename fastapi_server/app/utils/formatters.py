"""
Data Formatters

Formats data for API responses and display.
"""

from datetime import datetime
from typing import Optional


def format_power(watts: float) -> str:
    """Format power value with unit."""
    if watts >= 1000:
        return f"{watts / 1000:.2f} kW"
    return f"{watts:.1f} W"


def format_energy(kwh: float) -> str:
    """Format energy value with unit."""
    if kwh >= 1:
        return f"{kwh:.2f} kWh"
    return f"{kwh * 1000:.1f} Wh"


def format_cost(amount: float, currency: str = "₹") -> str:
    """Format cost with currency symbol."""
    return f"{currency}{amount:.2f}"


def format_duration(seconds: int) -> str:
    """Format duration in human-readable form."""
    if seconds < 60:
        return f"{seconds}s"
    elif seconds < 3600:
        return f"{seconds // 60}m {seconds % 60}s"
    else:
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        return f"{hours}h {minutes}m"


def format_timestamp(dt: Optional[datetime]) -> Optional[str]:
    """Format datetime to ISO string."""
    if dt is None:
        return None
    return dt.isoformat()
