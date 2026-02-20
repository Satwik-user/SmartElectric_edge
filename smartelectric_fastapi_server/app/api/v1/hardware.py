"""
Hardware Status API Endpoints

Get status and information about connected hardware sensors and actuators.
"""

from fastapi import APIRouter, HTTPException, Depends
import logging
from datetime import datetime

from app.dependencies import get_sensor_manager, get_relay_controller
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/status", summary="Get complete hardware status")
async def get_hardware_status(
    sensor_manager = Depends(get_sensor_manager),
    relay_controller = Depends(get_relay_controller)
):
    """
    Get complete hardware status.
    
    **Returns:**
    - Device information
    - Sensor connectivity status
    - Relay configuration
    - GPIO pin assignments
    """
    return {
        "device": {
            "id": settings.DEVICE_ID,
            "name": settings.DEVICE_NAME,
            "type": "jetson_nano",
            "location": settings.LOCATION
        },
        "sensors": {
            "smart_meter": {
                "type": "PZEM-004T",
                "connected": sensor_manager.smart_meter is not None,
                "port": settings.SMART_METER_PORT,
                "baudrate": settings.SMART_METER_BAUDRATE,
                "protocol": "ModBus RTU"
            },
            "dht22": {
                "type": "DHT22",
                "connected": sensor_manager.dht22 is not None,
                "pin": settings.DHT22_PIN,
                "measures": ["temperature", "humidity"]
            },
            "ads1115": {
                "type": "ADS1115 ADC",
                "enabled": settings.ADS1115_ENABLED,
                "address": hex(settings.ADS1115_ADDRESS),
                "purpose": "Current sensors (SCT-013)"
            }
        },
        "actuators": {
            "relays": {
                "count": len(settings.RELAY_PINS),
                "pins": settings.RELAY_PINS,
                "numbering": "BCM",
                "channels": [
                    {"id": i, "pin": pin, "state": relay_controller.get_state(i)}
                    for i, pin in enumerate(settings.RELAY_PINS)
                ]
            }
        },
        "configuration": {
            "sensor_reading_interval": settings.SENSOR_READING_INTERVAL,
            "data_upload_interval": settings.DATA_UPLOAD_INTERVAL
        },
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/sensors/reading", summary="Get current sensor readings")
async def get_current_sensor_reading(
    sensor_manager = Depends(get_sensor_manager)
):
    """
    Get current sensor readings directly from hardware.
    
    **Bypasses database** - reads sensors immediately.
    
    **Returns:**
    - All sensor values
    - Reading timestamp
    """
    try:
        readings = sensor_manager.read_all()
        
        return {
            "status": "success",
            "source": "live_hardware",
            "readings": readings,
            "sensors_active": {
                "smart_meter": sensor_manager.smart_meter is not None,
                "dht22": sensor_manager.dht22 is not None
            }
        }
        
    except Exception as e:
        logger.error(f"Failed to read sensors: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Failed to read sensors: {str(e)}"
        )


@router.get("/sensors/test", summary="Test all sensor connections")
async def test_sensors(
    sensor_manager = Depends(get_sensor_manager)
):
    """
    Test all sensor connections.
    
    **Performs:**
    - Individual sensor tests
    - Connectivity checks
    - Sample readings
    
    **Returns:**
    - Test results for each sensor
    - Pass/fail status
    """
    results = {}
    
    # Test smart meter
    try:
        if sensor_manager.smart_meter:
            reading = sensor_manager._read_smart_meter()
            results["smart_meter"] = {
                "status": "ok",
                "connected": True,
                "sample_reading": reading,
                "port": settings.SMART_METER_PORT
            }
        else:
            results["smart_meter"] = {
                "status": "not_connected",
                "connected": False,
                "port": settings.SMART_METER_PORT,
                "message": "Sensor not initialized"
            }
    except Exception as e:
        results["smart_meter"] = {
            "status": "error",
            "connected": False,
            "error": str(e)
        }
    
    # Test DHT22
    try:
        if sensor_manager.dht22:
            reading = sensor_manager._read_dht22()
            results["dht22"] = {
                "status": "ok" if reading.get('temperature') is not None else "read_error",
                "connected": True,
                "sample_reading": reading,
                "pin": settings.DHT22_PIN
            }
        else:
            results["dht22"] = {
                "status": "not_connected",
                "connected": False,
                "pin": settings.DHT22_PIN,
                "message": "Sensor not initialized"
            }
    except Exception as e:
        results["dht22"] = {
            "status": "error",
            "connected": False,
            "error": str(e)
        }
    
    # Overall status
    all_ok = all(r.get("status") == "ok" for r in results.values())
    
    return {
        "overall_status": "pass" if all_ok else "fail",
        "sensors_tested": len(results),
        "results": results,
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/gpio/info", summary="Get GPIO pin configuration")
async def get_gpio_info(
    relay_controller = Depends(get_relay_controller)
):
    """
    Get GPIO pin configuration.
    
    **Returns:**
    - Pin numbering mode (BCM)
    - Relay pin assignments
    - Sensor pin assignments
    - Current pin states
    """
    return {
        "mode": "BCM",
        "description": "Using BCM (Broadcom SOC channel) numbering",
        "relays": [
            {
                "id": i,
                "pin": pin,
                "state": "on" if relay_controller.get_state(i) else "off",
                "function": f"Relay {i}"
            }
            for i, pin in enumerate(settings.RELAY_PINS)
        ],
        "sensors": [
            {
                "pin": settings.DHT22_PIN,
                "function": "DHT22 Temperature/Humidity",
                "type": "input"
            }
        ],
        "i2c": {
            "enabled": settings.ADS1115_ENABLED,
            "devices": [
                {
                    "address": hex(settings.ADS1115_ADDRESS),
                    "type": "ADS1115 ADC"
                }
            ] if settings.ADS1115_ENABLED else []
        }
    }


@router.get("/system", summary="Get system information")
async def get_system_info():
    """
    Get Jetson Nano system information.
    
    **Returns:**
    - CPU usage
    - Memory usage
    - Disk usage
    - Temperature
    - Uptime
    """
    import psutil
    from datetime import datetime, timedelta
    
    try:
        # Get Jetson temperature
        try:
            with open('/sys/devices/virtual/thermal/thermal_zone0/temp', 'r') as f:
                cpu_temp = float(f.read().strip()) / 1000.0
        except:
            cpu_temp = None
        
        # Get system uptime
        try:
            with open('/proc/uptime', 'r') as f:
                uptime_seconds = float(f.read().split()[0])
                uptime = str(timedelta(seconds=int(uptime_seconds)))
        except:
            uptime = None
        
        return {
            "cpu": {
                "usage_percent": psutil.cpu_percent(interval=0.1),
                "count": psutil.cpu_count(),
                "temperature_celsius": cpu_temp
            },
            "memory": {
                "total_mb": round(psutil.virtual_memory().total / 1024 / 1024),
                "used_mb": round(psutil.virtual_memory().used / 1024 / 1024),
                "available_mb": round(psutil.virtual_memory().available / 1024 / 1024),
                "percent": psutil.virtual_memory().percent
            },
            "disk": {
                "total_gb": round(psutil.disk_usage('/').total / 1024 / 1024 / 1024, 1),
                "used_gb": round(psutil.disk_usage('/').used / 1024 / 1024 / 1024, 1),
                "free_gb": round(psutil.disk_usage('/').free / 1024 / 1024 / 1024, 1),
                "percent": psutil.disk_usage('/').percent
            },
            "uptime": uptime,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get system info: {e}")
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )