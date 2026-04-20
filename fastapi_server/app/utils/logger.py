"""
Logger Utilities

Provides pre-configured loggers for different modules.
"""

import logging


def get_logger(name: str) -> logging.Logger:
    """Get a named logger instance."""
    return logging.getLogger(f"smartelectric.{name}")
