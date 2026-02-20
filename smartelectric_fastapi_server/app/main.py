"""
SmartElectric Jetson Edge Server - Main Application

Optimized FastAPI server for Jetson Nano with:
- Hardware sensor integration
- GPIO relay control
- Local ML inference
- SQLite database
- Optional cloud sync
"""

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from contextlib import asynccontextmanager
import logging
import time
from pathlib import Path
import sys

from app.config import settings

# Setup logging before anything else
logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(settings.LOG_FILE),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)


# ============================================================================
# Application Lifespan (Startup & Shutdown)
# ============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Manage application lifespan for Jetson Nano.
    
    Startup:
    - Initialize SQLite database
    - Load ML models (optional)
    - Initialize hardware (sensors, relays)
    - Start background sensor reading
    - Start cloud sync (optional)
    
    Shutdown:
    - Stop background tasks
    - Cleanup GPIO
    - Close sensor connections
    """
    # ========== STARTUP ==========
    logger.info("=" * 70)
    logger.info("🚀 STARTING SMARTELECTRIC JETSON EDGE SERVER")
    logger.info("=" * 70)
    logger.info(f"Device ID: {settings.DEVICE_ID}")
    logger.info(f"Device Name: {settings.DEVICE_NAME}")
    logger.info(f"Port: {settings.PORT}")
    
    # Create directories
    Path("logs").mkdir(exist_ok=True)
    Path("data").mkdir(exist_ok=True)
    Path("models").mkdir(exist_ok=True)
    
    # 1. Initialize Database
    logger.info("📦 Initializing SQLite database...")
    try:
        from app.core.database import init_db, check_db_connection
        init_db()
        
        if check_db_connection():
            logger.info("✅ Database initialized and connected")
        else:
            logger.error("❌ Database connection failed")
    except Exception as e:
        logger.error(f"❌ Database initialization failed: {e}")
        # Continue anyway - we can buffer data in memory
    
    # 2. Initialize Hardware
    logger.info("🔧 Initializing hardware...")
    try:
        from app.hardware.sensor_manager import sensor_manager
        from app.hardware.relay_controller import relay_controller
        
        # Hardware is initialized in their __init__ methods
        app.state.sensor_manager = sensor_manager
        app.state.relay_controller = relay_controller
        
        logger.info("✅ Hardware initialized")
        logger.info(f"   - Smart Meter: {'Connected' if sensor_manager.smart_meter else 'Not available'}")
        logger.info(f"   - DHT22: {'Connected' if sensor_manager.dht22 else 'Not available'}")
        logger.info(f"   - Relays: {len(relay_controller.relay_pins)} channels")
        
    except Exception as e:
        logger.error(f"❌ Hardware initialization failed: {e}")
        app.state.sensor_manager = None
        app.state.relay_controller = None
    
    # 3. Load ML Models (Optional)
    logger.info("🧠 Loading ML models...")
    try:
        from app.services.forecaster_service import ForecasterService
        
        if settings.MODEL1_PATH.exists():
            app.state.forecaster_service = ForecasterService(
                model_path=str(settings.MODEL1_PATH),
                scaler_path=str(settings.SCALER_PATH),
                config_path=str(settings.CONFIG_PATH),
                device=settings.INFERENCE_DEVICE
            )
            logger.info("✅ ML models loaded")
        else:
            logger.warning("⚠️  ML models not found. Inference disabled.")
            app.state.forecaster_service = None
            
    except Exception as e:
        logger.warning(f"⚠️  Failed to load ML models: {e}")
        app.state.forecaster_service = None
    
    # 4. Start Background Sensor Reading
    logger.info("📡 Starting background sensor reader...")
    try:
        from app.tasks.sensor_reader import sensor_reader
        await sensor_reader.start()
        app.state.sensor_reader = sensor_reader
        logger.info(f"✅ Sensor reader started (interval: {settings.SENSOR_READING_INTERVAL}s)")
    except Exception as e:
        logger.error(f"❌ Failed to start sensor reader: {e}")
        app.state.sensor_reader = None
    
    # 5. Start Cloud Sync (Optional)
    if settings.CLOUD_SYNC_ENABLED:
        logger.info("☁️  Starting cloud sync service...")
        try:
            from app.services.cloud_sync_service import cloud_sync_service
            await cloud_sync_service.start()
            app.state.cloud_sync_service = cloud_sync_service
            logger.info(f"✅ Cloud sync started (interval: {settings.CLOUD_SYNC_INTERVAL}s)")
        except Exception as e:
            logger.error(f"❌ Failed to start cloud sync: {e}")
            app.state.cloud_sync_service = None
    else:
        logger.info("☁️  Cloud sync disabled")
        app.state.cloud_sync_service = None
    
    logger.info("=" * 70)
    logger.info("✅ JETSON EDGE SERVER READY")
    logger.info(f"📍 Server running at: http://0.0.0.0:{settings.PORT}")
    logger.info(f"📖 API Docs: http://0.0.0.0:{settings.PORT}/docs")
    logger.info(f"🔧 Device: {settings.DEVICE_NAME} ({settings.DEVICE_ID})")
    logger.info("=" * 70)
    
    yield
    
    # ========== SHUTDOWN ==========
    logger.info("=" * 70)
    logger.info("🛑 SHUTTING DOWN JETSON EDGE SERVER")
    logger.info("=" * 70)
    
    # Stop sensor reader
    if hasattr(app.state, 'sensor_reader') and app.state.sensor_reader:
        logger.info("Stopping sensor reader...")
        await app.state.sensor_reader.stop()
    
    # Stop cloud sync
    if hasattr(app.state, 'cloud_sync_service') and app.state.cloud_sync_service:
        logger.info("Stopping cloud sync...")
        await app.state.cloud_sync_service.stop()
    
    # Cleanup hardware
    if hasattr(app.state, 'relay_controller') and app.state.relay_controller:
        logger.info("Cleaning up GPIO...")
        app.state.relay_controller.cleanup()
    
    if hasattr(app.state, 'sensor_manager') and app.state.sensor_manager:
        logger.info("Closing sensor connections...")
        app.state.sensor_manager.close()
    
    logger.info("✅ GRACEFUL SHUTDOWN COMPLETE")
    logger.info("=" * 70)


# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title=settings.API_TITLE,
    description=settings.API_DESCRIPTION,
    version=settings.API_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)


# ============================================================================
# Middleware
# ============================================================================

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request Timing Middleware
@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    """Add X-Process-Time header to responses"""
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = f"{process_time:.4f}"
    return response


# ============================================================================
# Exception Handlers
# ============================================================================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle validation errors"""
    logger.error(f"Validation error: {exc}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "detail": exc.errors(),
            "body": exc.body
        }
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Handle general exceptions"""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "Internal server error",
            "message": str(exc) if settings.DEBUG else "An error occurred"
        }
    )


# ============================================================================
# Root & Health Endpoints
# ============================================================================

@app.get("/", tags=["Root"])
async def root():
    """
    Root endpoint - API information.
    
    Returns basic information about the edge server.
    """
    return {
        "service": settings.API_TITLE,
        "version": settings.API_VERSION,
        "device_id": settings.DEVICE_ID,
        "device_name": settings.DEVICE_NAME,
        "device_type": "jetson_nano",
        "status": "running",
        "docs": "/docs",
        "health": "/health"
    }


@app.get("/health", tags=["Health"])
async def health_check():
    """
    Comprehensive health check endpoint.
    
    Returns:
    - Overall status
    - Component status (database, hardware, models)
    - System metrics (CPU, memory, temperature)
    """
    import psutil
    
    health_status = {
        "status": "healthy",
        "device": {
            "id": settings.DEVICE_ID,
            "name": settings.DEVICE_NAME,
            "type": "jetson_nano"
        },
        "timestamp": datetime.utcnow().isoformat(),
        "components": {}
    }
    
    # Check database
    try:
        from app.core.database import check_db_connection
        health_status["components"]["database"] = {
            "status": "connected" if check_db_connection() else "disconnected",
            "type": "sqlite"
        }
    except Exception as e:
        health_status["components"]["database"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Check hardware
    try:
        if hasattr(app.state, 'sensor_manager'):
            sm = app.state.sensor_manager
            health_status["components"]["hardware"] = {
                "status": "connected",
                "sensors": {
                    "smart_meter": sm.smart_meter is not None,
                    "dht22": sm.dht22 is not None
                },
                "relays": len(settings.RELAY_PINS) if hasattr(app.state, 'relay_controller') else 0
            }
        else:
            health_status["components"]["hardware"] = {"status": "not_initialized"}
    except Exception as e:
        health_status["components"]["hardware"] = {
            "status": "error",
            "error": str(e)
        }
    
    # Check ML models
    health_status["components"]["ml_models"] = {
        "status": "loaded" if hasattr(app.state, 'forecaster_service') and app.state.forecaster_service else "not_loaded",
        "inference_device": settings.INFERENCE_DEVICE
    }
    
    # Check background tasks
    health_status["components"]["background_tasks"] = {
        "sensor_reader": {
            "running": hasattr(app.state, 'sensor_reader') and app.state.sensor_reader and app.state.sensor_reader.running
        },
        "cloud_sync": {
            "enabled": settings.CLOUD_SYNC_ENABLED,
            "running": hasattr(app.state, 'cloud_sync_service') and app.state.cloud_sync_service and app.state.cloud_sync_service.running
        }
    }
    
    # System metrics
    try:
        health_status["system"] = {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "memory_percent": psutil.virtual_memory().percent,
            "disk_percent": psutil.disk_usage('/').percent,
            "temperature": get_jetson_temperature()
        }
    except Exception as e:
        health_status["system"] = {"error": str(e)}
    
    # Determine overall status
    component_statuses = [
        comp.get("status", "unknown") 
        for comp in health_status["components"].values()
        if isinstance(comp, dict)
    ]
    
    if any(s == "error" for s in component_statuses):
        health_status["status"] = "degraded"
    elif all(s in ["connected", "loaded", "running"] for s in component_statuses if s != "not_loaded"):
        health_status["status"] = "healthy"
    
    return health_status


def get_jetson_temperature() -> float:
    """
    Get Jetson Nano CPU temperature.
    
    Returns temperature in Celsius, or None if unavailable.
    """
    try:
        with open('/sys/devices/virtual/thermal/thermal_zone0/temp', 'r') as f:
            temp = float(f.read().strip()) / 1000.0
            return round(temp, 1)
    except:
        return None


@app.get("/info", tags=["Info"])
async def get_device_info():
    """
    Get detailed device information.
    
    Returns configuration and capabilities.
    """
    return {
        "device": {
            "id": settings.DEVICE_ID,
            "name": settings.DEVICE_NAME,
            "type": "jetson_nano"
        },
        "configuration": {
            "sensor_reading_interval": settings.SENSOR_READING_INTERVAL,
            "data_upload_interval": settings.DATA_UPLOAD_INTERVAL,
            "data_retention_days": settings.DATA_RETENTION_DAYS
        },
        "hardware": {
            "smart_meter_port": settings.SMART_METER_PORT,
            "dht22_pin": settings.DHT22_PIN,
            "relay_pins": settings.RELAY_PINS
        },
        "capabilities": {
            "ml_inference": settings.MODEL1_PATH.exists(),
            "cloud_sync": settings.CLOUD_SYNC_ENABLED,
            "relay_control": len(settings.RELAY_PINS) > 0
        },
        "cloud": {
            "sync_enabled": settings.CLOUD_SYNC_ENABLED,
            "api_url": settings.CLOUD_API_URL if settings.CLOUD_SYNC_ENABLED else None
        }
    }


# ============================================================================
# Include API Routers
# ============================================================================

from app.api.v1 import sensor, dashboard, control, hardware
from app.dependencies import verify_api_key
from fastapi import Depends

# Sensor Data
app.include_router(
    sensor.router,
    prefix="/api/v1/sensor",
    tags=["📡 Sensors"],
    dependencies=[Depends(verify_api_key)]
)

# Dashboard
app.include_router(
    dashboard.router,
    prefix="/api/v1/dashboard",
    tags=["📊 Dashboard"],
    dependencies=[Depends(verify_api_key)]
)

# Control (Relays)
app.include_router(
    control.router,
    prefix="/api/v1/control",
    tags=["🎛️ Control"],
    dependencies=[Depends(verify_api_key)]
)

# Hardware Status
app.include_router(
    hardware.router,
    prefix="/api/v1/hardware",
    tags=["🔧 Hardware"],
    dependencies=[Depends(verify_api_key)]
)


# ============================================================================
# Additional Utility Endpoints
# ============================================================================

@app.post("/api/v1/system/reboot", tags=["System"])
async def reboot_system():
    """
    Reboot Jetson Nano.
    
    ⚠️ DANGEROUS: This will reboot the device!
    """
    import os
    logger.warning("🔄 System reboot requested!")
    os.system("sudo reboot")
    return {"message": "Rebooting..."}


@app.post("/api/v1/system/shutdown", tags=["System"])
async def shutdown_system():
    """
    Shutdown Jetson Nano.
    
    ⚠️ DANGEROUS: This will shut down the device!
    """
    import os
    logger.warning("🛑 System shutdown requested!")
    os.system("sudo shutdown -h now")
    return {"message": "Shutting down..."}


# ============================================================================
# Run Server
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    
    logger.info(f"Starting server on port {settings.PORT}...")
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=False,  # Disable reload on Jetson (uses too much memory)
        log_level=settings.LOG_LEVEL.lower(),
        access_log=True
    )