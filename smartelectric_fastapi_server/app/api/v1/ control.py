"""
Hardware Control API Endpoints

Control relays and actuators via GPIO on Jetson Nano.
"""

from fastapi import APIRouter, HTTPException, status, Depends
from typing import Dict, Optional
import logging

from app.dependencies import get_relay_controller
from app.config import settings

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/relay/{relay_id}/on", summary="Turn on relay")
async def turn_relay_on(
    relay_id: int,
    relay_controller = Depends(get_relay_controller)
):
    """
    Turn on relay by ID.
    
    **Parameters:**
    - relay_id: Relay number (0-based index or GPIO pin number)
    
    **Relay Mapping:**
    - 0: Relay on GPIO pin {settings.RELAY_PINS[0]} (e.g., AC)
    - 1: Relay on GPIO pin {settings.RELAY_PINS[1]} (e.g., Geyser)
    - 2: Relay on GPIO pin {settings.RELAY_PINS[2]} (e.g., Lights)
    - 3: Relay on GPIO pin {settings.RELAY_PINS[3]} (e.g., Fan)
    
    **Safety:**
    - Ensure appliances are safe to control remotely
    - Consider adding confirmation for high-power appliances
    """
    try:
        success = relay_controller.turn_on(relay_id)
        
        if success:
            pin = relay_controller.relay_pins[relay_id] if relay_id < len(relay_controller.relay_pins) else relay_id
            
            logger.info(f"✅ Relay {relay_id} (pin {pin}) turned ON")
            
            return {
                "status": "success",
                "relay_id": relay_id,
                "pin": pin,
                "state": "on",
                "message": f"Relay {relay_id} turned ON",
                "timestamp": datetime.utcnow().isoformat()
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to turn on relay"
            )
            
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Relay control error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/relay/{relay_id}/off", summary="Turn off relay")
async def turn_relay_off(
    relay_id: int,
    relay_controller = Depends(get_relay_controller)
):
    """Turn off relay by ID"""
    try:
        success = relay_controller.turn_off(relay_id)
        
        if success:
            pin = relay_controller.relay_pins[relay_id] if relay_id < len(relay_controller.relay_pins) else relay_id
            
            logger.info(f"✅ Relay {relay_id} (pin {pin}) turned OFF")
            
            return {
                "status": "success",
                "relay_id": relay_id,
                "pin": pin,
                "state": "off",
                "message": f"Relay {relay_id} turned OFF",
                "timestamp": datetime.utcnow().isoformat()
            }
        else:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to turn off relay"
            )
            
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Relay control error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/relay/{relay_id}/toggle", summary="Toggle relay state")
async def toggle_relay(
    relay_id: int,
    relay_controller = Depends(get_relay_controller)
):
    """
    Toggle relay state (ON → OFF or OFF → ON).
    
    **Useful for:**
    - Simple on/off switching
    - Remote control scenarios
    """
    try:
        success = relay_controller.toggle(relay_id)
        new_state = "on" if relay_controller.get_state(relay_id) else "off"
        pin = relay_controller.relay_pins[relay_id] if relay_id < len(relay_controller.relay_pins) else relay_id
        
        logger.info(f"✅ Relay {relay_id} (pin {pin}) toggled to {new_state.upper()}")
        
        return {
            "status": "success",
            "relay_id": relay_id,
            "pin": pin,
            "state": new_state,
            "message": f"Relay {relay_id} toggled to {new_state.upper()}",
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Relay toggle error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/relay/status", summary="Get all relay states")
async def get_relay_status(
    relay_controller = Depends(get_relay_controller)
):
    """
    Get status of all relays.
    
    **Returns:**
    - State of each relay
    - GPIO pin mapping
    - Total relay count
    """
    try:
        states = relay_controller.get_all_states()
        
        relays = [
            {
                "relay_id": relay_id,
                "pin": relay_controller.relay_pins[relay_id],
                "state": "on" if state else "off",
                "state_boolean": state
            }
            for relay_id, state in states.items()
        ]
        
        return {
            "total_relays": len(relays),
            "relays": relays,
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to get relay status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/relay/all/off", summary="Turn off all relays")
async def turn_all_relays_off(
    relay_controller = Depends(get_relay_controller)
):
    """
    Emergency: Turn off all relays.
    
    **Use Cases:**
    - Emergency shutdown
    - System maintenance
    - Safety override
    
    ⚠️ **Warning:** This will turn off ALL controlled appliances!
    """
    try:
        relay_controller.turn_all_off()
        
        logger.warning("🚨 ALL RELAYS TURNED OFF")
        
        return {
            "status": "success",
            "message": "All relays turned OFF",
            "relay_count": len(relay_controller.relay_pins),
            "timestamp": datetime.utcnow().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Failed to turn off all relays: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.post("/appliance/{appliance_name}/{action}", summary="Control appliance by name")
async def control_appliance(
    appliance_name: str,
    action: str,
    relay_controller = Depends(get_relay_controller)
):
    """
    Control appliance by name.
    
    **Appliance Names:**
    - ac, air_conditioner → Relay 0
    - geyser, water_heater → Relay 1
    - lights → Relay 2
    - fan → Relay 3
    
    **Actions:**
    - on: Turn on appliance
    - off: Turn off appliance
    - toggle: Toggle state
    
    **Example:**
    ```
    POST /api/v1/control/appliance/ac/on
    POST /api/v1/control/appliance/geyser/off
    POST /api/v1/control/appliance/fan/toggle
    ```
    """
    # Appliance to relay mapping
    appliance_map = {
        "ac": 0,
        "air_conditioner": 0,
        "geyser": 1,
        "water_heater": 1,
        "heater": 1,
        "lights": 2,
        "lighting": 2,
        "fan": 3,
        "exhaust": 3
    }
    
    appliance_lower = appliance_name.lower()
    relay_id = appliance_map.get(appliance_lower)
    
    if relay_id is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown appliance: {appliance_name}. Valid names: {list(appliance_map.keys())}"
        )
    
    action_lower = action.lower()
    
    if action_lower == "on":
        return await turn_relay_on(relay_id, relay_controller)
    elif action_lower == "off":
        return await turn_relay_off(relay_id, relay_controller)
    elif action_lower == "toggle":
        return await toggle_relay(relay_id, relay_controller)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid action: {action}. Use 'on', 'off', or 'toggle'"
        )


@router.post("/schedule/{appliance_name}", summary="Schedule appliance control")
async def schedule_appliance_control(
    appliance_name: str,
    action: str,
    delay_seconds: int
):
    """
    Schedule appliance control (future feature).
    
    **Not yet implemented** - placeholder for future scheduling feature.
    
    Would allow:
    - Turn on AC in 30 minutes
    - Turn off geyser after 2 hours
    - Scheduled automation
    """
    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail="Scheduling feature coming soon"
    )