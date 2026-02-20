"""
Security & Authentication for Jetson Nano Edge Server

JWT tokens, API keys, password hashing, and access control.
Simplified for edge deployment.
"""

from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from passlib.context import CryptContext
from jose import JWTError, jwt
import secrets
import hashlib
import logging
import re

from app.config import settings

logger = logging.getLogger(__name__)

# Password hashing context
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ============================================================================
# Password Hashing
# ============================================================================

def get_password_hash(password: str) -> str:
    """
    Hash password using bcrypt.
    
    Args:
        password: Plain text password
    
    Returns:
        Hashed password
    """
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify password against hash.
    
    Args:
        plain_password: Plain text password
        hashed_password: Hashed password
    
    Returns:
        True if password matches
    """
    return pwd_context.verify(plain_password, hashed_password)


# ============================================================================
# JWT Token Management
# ============================================================================

def create_access_token(
    data: Dict[str, Any],
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Create JWT access token.
    
    Args:
        data: Data to encode (e.g., {"sub": "device_id"})
        expires_delta: Token expiration time
    
    Returns:
        Encoded JWT token
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "access",
        "device": settings.DEVICE_ID
    })
    
    encoded_jwt = jwt.encode(
        to_encode,
        settings.JWT_SECRET,
        algorithm=settings.JWT_ALGORITHM
    )
    
    return encoded_jwt


def verify_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Verify and decode JWT token.
    
    Args:
        token: JWT token string
    
    Returns:
        Decoded token payload or None if invalid
    """
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET,
            algorithms=[settings.JWT_ALGORITHM]
        )
        return payload
    except JWTError as e:
        logger.warning(f"Token verification failed: {e}")
        return None


# ============================================================================
# API Key Management
# ============================================================================

def create_api_key(prefix: str = "jetson") -> str:
    """
    Generate secure API key for edge device.
    
    Args:
        prefix: Key prefix (default: "jetson")
    
    Returns:
        API key in format: prefix_randomstring
    """
    random_part = secrets.token_urlsafe(32)
    api_key = f"{prefix}_{random_part}"
    return api_key


def hash_api_key(api_key: str) -> str:
    """
    Hash API key for storage.
    
    Args:
        api_key: Plain API key
    
    Returns:
        SHA-256 hash
    """
    return hashlib.sha256(api_key.encode()).hexdigest()


def verify_api_key(plain_key: str, hashed_key: str) -> bool:
    """
    Verify API key against hash.
    
    Args:
        plain_key: Plain API key
        hashed_key: Hashed API key
    
    Returns:
        True if key matches
    """
    return hash_api_key(plain_key) == hashed_key


# ============================================================================
# Input Sanitization (Edge Specific)
# ============================================================================

def sanitize_device_id(device_id: str) -> str:
    """
    Sanitize device ID.
    
    Args:
        device_id: Device identifier
    
    Returns:
        Sanitized device ID
    """
    # Only allow alphanumeric, underscore, hyphen
    return re.sub(r'[^a-zA-Z0-9_-]', '', device_id)[:50]


def sanitize_string(
    text: str,
    max_length: int = 1000,
    allow_special_chars: bool = False
) -> str:
    """
    Sanitize user input string.
    
    Args:
        text: Input text
        max_length: Maximum length
        allow_special_chars: Allow special characters
    
    Returns:
        Sanitized string
    """
    if not text:
        return ""
    
    text = str(text)
    text = text[:max_length]
    text = text.replace('\x00', '')
    text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\r\t')
    text = text.strip()
    
    if not allow_special_chars:
        text = re.sub(r'[^\w\s\-_.,!?@]', '', text)
    
    return text


# ============================================================================
# Permissions (Simplified for Edge)
# ============================================================================

class Permission:
    """Permission constants"""
    READ = "read"
    WRITE = "write"
    CONTROL = "control"
    ADMIN = "admin"


def check_permission(required_permission: str) -> bool:
    """
    Check if action is allowed on edge device.
    
    On Jetson edge, all authenticated requests have full permissions.
    This is simplified compared to cloud server.
    
    Args:
        required_permission: Required permission
    
    Returns:
        True (all authenticated users have full access on edge)
    """
    return True


# ============================================================================
# Rate Limiting (Lightweight for Edge)
# ============================================================================

class SimpleRateLimiter:
    """
    Simple in-memory rate limiter for edge device.
    
    Lightweight implementation suitable for single-device deployment.
    """
    
    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = {}
    
    def is_allowed(self, client_id: str) -> bool:
        """
        Check if request is allowed.
        
        Args:
            client_id: Client identifier (IP address)
        
        Returns:
            True if allowed, False if rate limit exceeded
        """
        import time
        
        current_time = time.time()
        
        if client_id not in self.requests:
            self.requests[client_id] = []
        
        # Remove old requests
        self.requests[client_id] = [
            ts for ts in self.requests[client_id]
            if current_time - ts < self.window_seconds
        ]
        
        # Check limit
        if len(self.requests[client_id]) >= self.max_requests:
            return False
        
        # Add current request
        self.requests[client_id].append(current_time)
        return True
    
    def reset(self, client_id: str):
        """Reset rate limit for client"""
        if client_id in self.requests:
            del self.requests[client_id]


# Global rate limiter instance
rate_limiter = SimpleRateLimiter(
    max_requests=settings.RATE_LIMIT_PER_MINUTE,
    window_seconds=60
)


# ============================================================================
# Security Validation
# ============================================================================

def validate_device_id(device_id: str) -> bool:
    """
    Validate device ID format.
    
    Args:
        device_id: Device identifier
    
    Returns:
        True if valid
    """
    pattern = r'^[a-zA-Z0-9_-]{3,50}$'
    return bool(re.match(pattern, device_id))


def validate_relay_id(relay_id: int) -> bool:
    """
    Validate relay ID.
    
    Args:
        relay_id: Relay number
    
    Returns:
        True if valid
    """
    return 0 <= relay_id < len(settings.RELAY_PINS)


logger.info("Security module loaded (Jetson Edge)")
logger.info(f"JWT algorithm: {settings.JWT_ALGORITHM}")
logger.info(f"Access token expiry: {settings.ACCESS_TOKEN_EXPIRE_MINUTES} minutes")