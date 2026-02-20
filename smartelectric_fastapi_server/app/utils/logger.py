"""
Custom Logging Configuration

Centralized logging setup with structured logging, rotation, and filtering.
"""

import logging
import logging.handlers
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime
import json
from functools import wraps
import time

from app.config import settings


# ============================================================================
# Custom Log Formatter
# ============================================================================

class ColoredFormatter(logging.Formatter):
    """
    Colored log formatter for console output.
    
    Colors:
    - DEBUG: Cyan
    - INFO: Green
    - WARNING: Yellow
    - ERROR: Red
    - CRITICAL: Red + Bold
    """
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[1;31m', # Bold Red
        'RESET': '\033[0m'        # Reset
    }
    
    def format(self, record):
        # Add color to level name
        levelname = record.levelname
        if levelname in self.COLORS:
            record.levelname = (
                f"{self.COLORS[levelname]}{levelname}{self.COLORS['RESET']}"
            )
        
        return super().format(record)


class JSONFormatter(logging.Formatter):
    """
    JSON formatter for structured logging.
    
    Outputs logs in JSON format for easy parsing and analysis.
    """
    
    def format(self, record):
        log_data = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno
        }
        
        # Add exception info if present
        if record.exc_info:
            log_data['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, 'user_id'):
            log_data['user_id'] = record.user_id
        
        if hasattr(record, 'request_id'):
            log_data['request_id'] = record.request_id
        
        return json.dumps(log_data)


# ============================================================================
# Logging Setup
# ============================================================================

def setup_logging(
    log_level: str = None,
    log_file: str = None,
    json_logs: bool = False,
    console_logs: bool = True
):
    """
    Set up application logging.
    
    Args:
        log_level: Logging level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: Path to log file
        json_logs: Use JSON formatter
        console_logs: Enable console logging
    
    Example:
        >>> setup_logging(
        ...     log_level="INFO",
        ...     log_file="logs/app.log",
        ...     json_logs=False,
        ...     console_logs=True
        ... )
    """
    # Get log level from settings
    if log_level is None:
        log_level = settings.LOG_LEVEL
    
    if log_file is None:
        log_file = settings.LOG_FILE
    
    # Create logs directory
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # Remove existing handlers
    root_logger.handlers.clear()
    
    # Console handler
    if console_logs:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        
        if json_logs:
            console_formatter = JSONFormatter()
        else:
            console_formatter = ColoredFormatter(
                '%(asctime)s - %(name)-20s - %(levelname)-8s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
        
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
    
    # File handler with rotation
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=10 * 1024 * 1024,  # 10 MB
        backupCount=5,
        encoding='utf-8'
    )
    file_handler.setLevel(log_level)
    
    if json_logs:
        file_formatter = JSONFormatter()
    else:
        file_formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
    
    file_handler.setFormatter(file_formatter)
    root_logger.addHandler(file_handler)
    
    # Error file handler (only errors and above)
    error_log_file = log_path.parent / "error.log"
    error_handler = logging.handlers.RotatingFileHandler(
        error_log_file,
        maxBytes=10 * 1024 * 1024,
        backupCount=5,
        encoding='utf-8'
    )
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(file_formatter)
    root_logger.addHandler(error_handler)
    
    # Suppress noisy loggers
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("asyncio").setLevel(logging.WARNING)
    logging.getLogger("paho").setLevel(logging.WARNING)
    
    root_logger.info("=" * 70)
    root_logger.info(f"Logging initialized: level={log_level}")
    root_logger.info(f"Log file: {log_file}")
    root_logger.info("=" * 70)


def get_logger(name: str) -> logging.Logger:
    """
    Get logger instance.
    
    Args:
        name: Logger name (usually __name__)
    
    Returns:
        Logger instance
    
    Example:
        >>> logger = get_logger(__name__)
        >>> logger.info("Application started")
    """
    return logging.getLogger(name)


# ============================================================================
# Logging Decorators
# ============================================================================

def log_function_call(logger: Optional[logging.Logger] = None):
    """
    Decorator to log function calls.
    
    Args:
        logger: Logger instance (optional)
    
    Example:
        >>> @log_function_call()
        ... def my_function(x, y):
        ...     return x + y
    """
    def decorator(func):
        nonlocal logger
        if logger is None:
            logger = logging.getLogger(func.__module__)
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            logger.debug(
                f"Calling {func.__name__} with args={args}, kwargs={kwargs}"
            )
            
            try:
                result = func(*args, **kwargs)
                logger.debug(f"{func.__name__} returned: {result}")
                return result
            except Exception as e:
                logger.error(
                    f"{func.__name__} raised {type(e).__name__}: {e}",
                    exc_info=True
                )
                raise
        
        return wrapper
    return decorator


def log_performance(logger: Optional[logging.Logger] = None, threshold_ms: float = 1000):
    """
    Decorator to log function performance.
    
    Args:
        logger: Logger instance
        threshold_ms: Log warning if execution exceeds this (milliseconds)
    
    Example:
        >>> @log_performance(threshold_ms=500)
        ... def slow_function():
        ...     time.sleep(1)
    """
    def decorator(func):
        nonlocal logger
        if logger is None:
            logger = logging.getLogger(func.__module__)
        
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                elapsed_ms = (time.time() - start_time) * 1000
                
                if elapsed_ms > threshold_ms:
                    logger.warning(
                        f"{func.__name__} took {elapsed_ms:.2f}ms "
                        f"(threshold: {threshold_ms}ms)"
                    )
                else:
                    logger.debug(f"{func.__name__} took {elapsed_ms:.2f}ms")
                
                return result
            
            except Exception as e:
                elapsed_ms = (time.time() - start_time) * 1000
                logger.error(
                    f"{func.__name__} failed after {elapsed_ms:.2f}ms: {e}",
                    exc_info=True
                )
                raise
        
        return wrapper
    return decorator


# ============================================================================
# Structured Logging Helpers
# ============================================================================

class LogContext:
    """
    Context manager for structured logging.
    
    Example:
        >>> with LogContext(logger, user_id="123", request_id="abc"):
        ...     logger.info("Processing request")
    """
    
    def __init__(self, logger: logging.Logger, **context):
        self.logger = logger
        self.context = context
        self.old_factory = None
    
    def __enter__(self):
        # Save old factory
        self.old_factory = logging.getLogRecordFactory()
        
        # Create new factory that adds context
        def record_factory(*args, **kwargs):
            record = self.old_factory(*args, **kwargs)
            for key, value in self.context.items():
                setattr(record, key, value)
            return record
        
        logging.setLogRecordFactory(record_factory)
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        # Restore old factory
        if self.old_factory:
            logging.setLogRecordFactory(self.old_factory)


def log_with_context(logger: logging.Logger, level: int, message: str, **context):
    """
    Log message with additional context.
    
    Args:
        logger: Logger instance
        level: Log level
        message: Log message
        **context: Additional context fields
    
    Example:
        >>> log_with_context(
        ...     logger,
        ...     logging.INFO,
        ...     "User logged in",
        ...     user_id="123",
        ...     ip_address="192.168.1.1"
        ... )
    """
    extra = {k: v for k, v in context.items()}
    logger.log(level, message, extra=extra)


# ============================================================================
# Log Analysis Helpers
# ============================================================================

def parse_log_file(log_file: str, level: str = None) -> list:
    """
    Parse log file and return structured data.
    
    Args:
        log_file: Path to log file
        level: Filter by log level (optional)
    
    Returns:
        List of log entries
    """
    entries = []
    
    with open(log_file, 'r') as f:
        for line in f:
            try:
                # Try JSON parsing first
                entry = json.loads(line)
                
                if level is None or entry.get('level') == level:
                    entries.append(entry)
            
            except json.JSONDecodeError:
                # Plain text log
                if level is None or level in line:
                    entries.append({'raw': line.strip()})
    
    return entries


def get_error_summary(log_file: str, hours: int = 24) -> dict:
    """
    Get summary of errors from log file.
    
    Args:
        log_file: Path to log file
        hours: Look back this many hours
    
    Returns:
        Error summary dictionary
    """
    from collections import Counter
    
    cutoff_time = datetime.utcnow() - timedelta(hours=hours)
    errors = []
    
    for entry in parse_log_file(log_file, level="ERROR"):
        try:
            timestamp = datetime.fromisoformat(entry.get('timestamp', ''))
            if timestamp >= cutoff_time:
                errors.append(entry.get('message', 'Unknown error'))
        except:
            pass
    
    return {
        'total_errors': len(errors),
        'unique_errors': len(set(errors)),
        'most_common': Counter(errors).most_common(10),
        'time_range_hours': hours
    }


# Initialize logging on import
setup_logging()

logger = get_logger(__name__)
logger.info("Logging utilities loaded")