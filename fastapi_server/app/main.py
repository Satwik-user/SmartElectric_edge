"""
SmartElectric FastAPI Application Entry Point
... [previous docstring] ...
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.core.database import engine, Base, init_db
from app.core.mqtt_client import mqtt_manager
from app.core.logging_config import setup_logging
from app.api.v1 import (
    sensors,
    appliances,
    control,
    dashboard,
    analytics,
    health,
    admin,
)
from app.api.websocket import router as ws_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup and shutdown events.
    """
    # === STARTUP ===
    setup_logging()
    logger.info("=" * 60)
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"Environment: {settings.APP_ENV}")
    logger.info("=" * 60)

    # Initialize database tables
    try:
        init_db()
        logger.info("✅ Database initialized successfully")
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")

    # Connect MQTT client (for publishing relay commands)
    try:
        logger.info("Connecting to MQTT broker...")
        mqtt_manager.connect()
        logger.info("✅ MQTT client connected successfully")
    except Exception as e:
        logger.warning(f"⚠️  MQTT connection failed: {e}")
        logger.warning("Continuing without MQTT - read-only endpoints will work")

    logger.info(f"Server running on http://{settings.HOST}:{settings.PORT}")
    logger.info(f"API docs: http://{settings.HOST}:{settings.PORT}/docs")

    yield

    # === SHUTDOWN ===
    logger.info("Shutting down SmartElectric API...")
    try:
        mqtt_manager.disconnect()
        logger.info("✅ MQTT client disconnected")
    except Exception as e:
        logger.error(f"Error disconnecting MQTT: {e}")
    
    logger.info("Shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.APP_NAME,
    description=(
        "SmartElectric Edge IoT Energy Monitoring & Control System API. "
        "Monitors 4 appliances (Light, TV, Fridge, Fan) via SCT-013 current sensors, "
        "controls relays, and provides real-time analytics."
    ),
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# === Register API Routers ===
app.include_router(health.router, tags=["Health"])
app.include_router(sensors.router, prefix="/api/v1/sensors", tags=["Sensors"])
app.include_router(appliances.router, prefix="/api/v1/appliances", tags=["Appliances"])
app.include_router(control.router, prefix="/api/v1/control", tags=["Control"])
app.include_router(dashboard.router, prefix="/api/v1/dashboard", tags=["Dashboard"])
app.include_router(analytics.router, prefix="/api/v1/analytics", tags=["Analytics"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])
app.include_router(ws_router, tags=["WebSocket"])


@app.get("/", include_in_schema=False)
async def root():
    """Root endpoint - redirects to API docs."""
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
    }