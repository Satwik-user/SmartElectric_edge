"""
Relay Control Endpoints

GET  /api/v1/control/relay/status          - Get relay states
POST /api/v1/control/relay/all             - Control all relays (MUST BE BEFORE /{name})
POST /api/v1/control/relay/{name}          - Control single relay
GET  /api/v1/control/relay/{name}/history  - Relay control history
"""

import logging
from typing import List

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.dependencies import get_db, verify_api_key
from app.models.schemas import (RelayControlAllRequest, RelayControlRequest,
                                RelayControlResponse, RelayEventResponse,
                                RelayStatusResponse)
from app.services import database_service, mqtt_service

logger = logging.getLogger(__name__)
router = APIRouter()


@router.get("/relay/status", response_model=RelayStatusResponse)
async def get_relay_status(db: Session = Depends(get_db)):
    """
    Get current relay states for all appliances.

    Returns ON/OFF status for: light, tv, fridge, fan
    """
    relay_states = database_service.get_relay_status(db)

    # Get last update time
    latest = database_service.get_relay_history(db, limit=1)
    last_updated = latest[0].timestamp if latest else None

    return RelayStatusResponse(
        relays=relay_states,
        last_updated=last_updated,
    )


# ⚠️ IMPORTANT: This MUST come BEFORE the /{name} route
# Otherwise FastAPI will match "/relay/all" as "/relay/{name}" where name="all"
@router.post("/relay/all", response_model=dict)
async def control_all_relays(
    body: RelayControlAllRequest,
    db: Session = Depends(get_db),
    _auth: bool = Depends(verify_api_key),
):
    """
    Control all relays at once (master ON/OFF).

    ⚠️ Use with caution! This affects all connected appliances.

    Request body:
    ```json
    {
      "state": true   // true = turn ON all, false = turn OFF all
    }
    ```

    Response:
    ```json
    {
      "success": true,
      "requested_state": "ON",
      "message": "All relays turned ON",
      "mqtt_published": true,
      "results": {
        "light": {"state": "ON", "logged": true},
        "tv": {"state": "ON", "logged": true},
        "fridge": {"state": "ON", "logged": true},
        "fan": {"state": "ON", "logged": true}
      },
      "timestamp": "2026-03-06T..."
    }
    ```
    """
    result = mqtt_service.control_all_relays(
        db=db,
        state=body.state,
        source="api",
    )
    return result


# This route MUST come AFTER "/relay/all"
@router.post("/relay/{name}", response_model=RelayControlResponse)
async def control_single_relay(
    name: str = Path(description="Appliance name: light, tv, fridge, fan"),
    body: RelayControlRequest = ...,
    db: Session = Depends(get_db),
    _auth: bool = Depends(verify_api_key),
):
    """
    Control a single relay (turn ON or OFF).

    This sends an MQTT command to the ESP32 which physically
    toggles the relay connected to the appliance.

    Flow: API → MQTT → ESP32 → Relay → Appliance

    Path parameters:
    - name: light, tv, fridge, or fan

    Request body:
    ```json
    {
      "state": true   // true = ON, false = OFF
    }
    ```

    Response:
    ```json
    {
      "success": true,
      "relay_name": "light",
      "requested_state": "ON",
      "message": "Light turned ON",
      "mqtt_published": true,
      "timestamp": "2026-03-06T..."
    }
    ```
    """
    result = mqtt_service.control_relay(
        db=db,
        relay_name=name,
        state=body.state,
        source="api",
    )
    return result


@router.get("/relay/{name}/history", response_model=List[RelayEventResponse])
async def get_relay_history(
    name: str = Path(description="Appliance name: light, tv, fridge, fan"),
    limit: int = Query(default=50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    """
    Get relay control history for a specific appliance.

    Shows who turned what on/off and when (source tracking).

    Path parameters:
    - name: light, tv, fridge, or fan

    Query parameters:
    - limit: Maximum number of events to return (1-500, default 50)

    Response:
    ```json
    [
      {
        "id": 1,
        "timestamp": "2026-03-06T...",
        "relay_name": "light",
        "state": 1,
        "state_label": "ON",
        "source": "api"
      },
      ...
    ]
    ```
    """
    # Validate name
    name = mqtt_service.validate_appliance_name(name)

    events = database_service.get_relay_history(db, relay_name=name, limit=limit)

    return [
        RelayEventResponse(
            id=e.id,
            timestamp=e.timestamp,
            relay_name=e.relay_name,
            state=e.state,
            state_label="ON" if e.state else "OFF",
            source=e.source or "unknown",
        )
        for e in events
    ]
