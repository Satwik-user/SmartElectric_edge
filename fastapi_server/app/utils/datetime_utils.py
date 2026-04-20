"""
DateTime Helper Utilities

Common datetime operations used across the application.
"""

from datetime import datetime, timedelta


def utcnow() -> datetime:
    """Get current UTC datetime."""
    return datetime.utcnow()


def hours_ago(hours: int) -> datetime:
    """Get datetime N hours ago."""
    return datetime.utcnow() - timedelta(hours=hours)


def days_ago(days: int) -> datetime:
    """Get datetime N days ago."""
    return datetime.utcnow() - timedelta(days=days)


def today_start() -> datetime:
    """Get start of today (midnight UTC)."""
    now = datetime.utcnow()
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def seconds_since(dt: datetime) -> float:
    """Get seconds elapsed since a datetime."""
    return (datetime.utcnow() - dt).total_seconds()


def is_recent(dt: datetime, max_age_seconds: int = 30) -> bool:
    """Check if a datetime is within the last N seconds."""
    return seconds_since(dt) < max_age_seconds
