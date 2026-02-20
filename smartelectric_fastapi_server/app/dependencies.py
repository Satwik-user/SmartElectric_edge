"""
FastAPI Dependencies

Reusable dependencies for:
- Authentication & authorization
- Database sessions
- Service injection
- Request validation
"""

from fastapi import Header, HTTPException, Depends, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from typing import Optional, Generator
from sqlalchemy.orm import Session
import logging

from app.config import settings
from app.core.database import SessionLocal

logger = logging.getLogger(__name__)

# HTTP Bearer token scheme
security = HTTPBearer()


# ============================================================================
# Security Dependencies
# ============================================================================

async def verify_api_key(x_api_key: str = Header(..., description="API Key")) -> str:
    """
    Verify API key from request header.
    
    Usage:
        @app.get("/protected")
        async def protected_route(api_key: str = Depends(verify_api_key)):
            return {"message": "Authorized"}
    
    Args:
        x_api_key: API key from X-API-Key header
    
    Returns:
        str: The validated API key
    
    Raises:
        HTTPException: If API key is invalid
    """
    if x_api_key != settings.API_KEY:
        logger.warning(f"Invalid API key attempt: {x_api_key[:10]}...")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "Bearer"}
        )
    return x_api_key


async def verify_bearer_token(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> str:
    """
    Verify Bearer token from Authorization header.
    
    Args:
        credentials: Bearer token credentials
    
    Returns:
        str: The validated token
    
    Raises:
        HTTPException: If token is invalid
    """
    token = credentials.credentials
    
    # Simple token validation (replace with JWT validation in production)
    if token != settings.API_KEY:
        logger.warning("Invalid bearer token attempt")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token",
            headers={"WWW-Authenticate": "Bearer"}
        )
    
    return token


def verify_admin_access(api_key: str = Depends(verify_api_key)) -> bool:
    """
    Verify admin access.
    
    On Jetson, all authenticated requests have admin access.
    In production, implement role-based access control.
    
    Args:
        api_key: Validated API key
    
    Returns:
        bool: True if user has admin access
    """
    return True


# ============================================================================
# Database Dependencies
# ============================================================================

def get_db() -> Generator[Session, None, None]:
    """
    Provide database session for request.
    
    Usage:
        @app.get("/data")
        async def get_data(db: Session = Depends(get_db)):
            return db.query(Model).all()
    
    Yields:
        Session: SQLAlchemy database session
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ============================================================================
# Service Dependencies
# ============================================================================

def get_forecaster_service(request: Request):
    """
    Get forecaster service (Model-1) from application state.
    
    Args:
        request: FastAPI request object
    
    Returns:
        ForecasterService: Model-1 inference service
    
    Raises:
        HTTPException: If service is not available
    """
    if not hasattr(request.app.state, 'forecaster_service') or not request.app.state.forecaster_service:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML inference service not available. Models may not be loaded."
        )
    return request.app.state.forecaster_service


def get_sensor_manager(request: Request):
    """
    Get sensor manager from application state.
    
    Args:
        request: FastAPI request object
    
    Returns:
        SensorManager: Hardware sensor manager
    
    Raises:
        HTTPException: If sensor manager is not available
    """
    if not hasattr(request.app.state, 'sensor_manager') or not request.app.state.sensor_manager:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Sensor manager not available"
        )
    return request.app.state.sensor_manager


def get_relay_controller(request: Request):
    """
    Get relay controller from application state.
    
    Args:
        request: FastAPI request object
    
    Returns:
        RelayController: GPIO relay controller
    
    Raises:
        HTTPException: If relay controller is not available
    """
    if not hasattr(request.app.state, 'relay_controller') or not request.app.state.relay_controller:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Relay controller not available"
        )
    return request.app.state.relay_controller


# ============================================================================
# Validation Dependencies
# ============================================================================

async def validate_timestamp_range(
    start_time: Optional[str] = None,
    end_time: Optional[str] = None
) -> tuple:
    """
    Validate timestamp range for queries.
    
    Args:
        start_time: Start timestamp (ISO format)
        end_time: End timestamp (ISO format)
    
    Returns:
        tuple: (start_datetime, end_datetime)
    
    Raises:
        HTTPException: If timestamps are invalid
    """
    from datetime import datetime
    
    if start_time and end_time:
        try:
            start_dt = datetime.fromisoformat(start_time.replace('Z', '+00:00'))
            end_dt = datetime.fromisoformat(end_time.replace('Z', '+00:00'))
            
            if start_dt >= end_dt:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="start_time must be before end_time"
                )
            
            return start_dt, end_dt
        except ValueError as e:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid timestamp format: {str(e)}"
            )
    
    return None, None


# ============================================================================
# Rate Limiting Dependencies
# ============================================================================

class RateLimiter:
    """Simple in-memory rate limiter for edge device"""
    
    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = {}  # {client_ip: [timestamps]}
    
    async def check_rate_limit(self, request: Request):
        """
        Check if client has exceeded rate limit.
        
        Args:
            request: FastAPI request
        
        Raises:
            HTTPException: If rate limit exceeded
        """
        import time
        
        client_ip = request.client.host
        current_time = time.time()
        
        # Initialize client if not exists
        if client_ip not in self.requests:
            self.requests[client_ip] = []
        
        # Remove old requests outside window
        self.requests[client_ip] = [
            ts for ts in self.requests[client_ip]
            if current_time - ts < self.window_seconds
        ]
        
        # Check limit
        if len(self.requests[client_ip]) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Rate limit exceeded. Max {self.max_requests} requests per {self.window_seconds} seconds"
            )
        
        # Add current request
        self.requests[client_ip].append(current_time)


# Global rate limiter instance
rate_limiter = RateLimiter(
    max_requests=settings.RATE_LIMIT_PER_MINUTE,
    window_seconds=60
)


async def check_rate_limit(request: Request):
    """
    Rate limiting dependency.
    
    Usage:
        @app.get("/limited", dependencies=[Depends(check_rate_limit)])
        async def limited_endpoint():
            return {"message": "Success"}
    """
    await rate_limiter.check_rate_limit(request)


logger.info("Dependencies module loaded")