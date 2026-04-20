# 🔌 SmartElectric FastAPI Server

REST API backend for the SmartElectric IoT Energy Monitoring & Control System.

## Overview

This FastAPI server runs on the **Jetson Nano** and provides:
- REST API endpoints for sensor data, appliance control, and analytics
- MQTT command publishing for relay control (ESP32 communication)
- WebSocket support for real-time data streaming
- SQLite database access (shared with MQTT Worker)

## Architecture

```
Streamlit Dashboard → FastAPI Server → SQLite Database (READ)
                                     → MQTT Broker → ESP32 (WRITE commands)
```

## Quick Start

### 1. Setup Virtual Environment

```bash
cd smartelectric_fastapi_server
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env with your settings (MQTT broker IP, database path, etc.)
```

### 3. Run Development Server

```bash
python run.py
```

Server will start at: `http://0.0.0.0:8000`

### 4. Access API Documentation

- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | System health check |
| GET | `/api/v1/sensors/latest` | Latest sensor reading |
| GET | `/api/v1/sensors/history` | Historical sensor data |
| GET | `/api/v1/sensors/statistics` | Power statistics |
| GET | `/api/v1/appliances/all/current` | All appliance states |
| GET | `/api/v1/appliances/{name}/history` | Appliance history |
| GET | `/api/v1/appliances/{name}/statistics` | Appliance statistics |
| GET | `/api/v1/control/relay/status` | Relay states |
| POST | `/api/v1/control/relay/{name}` | Control single relay |
| POST | `/api/v1/control/relay/all` | Control all relays |
| GET | `/api/v1/control/relay/{name}/history` | Relay event history |
| GET | `/api/v1/dashboard/stats` | Dashboard summary |
| GET | `/api/v1/dashboard/realtime` | Real-time snapshot |
| GET | `/api/v1/analytics/power-statistics` | Power analytics |
| GET | `/api/v1/analytics/cost-estimation` | Cost breakdown |
| GET | `/api/v1/analytics/peak-hours` | Peak hours analysis |
| WS | `/ws/realtime` | WebSocket real-time stream |

## Running Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Production Deployment (Systemd)

```bash
# Copy service file
sudo cp ../edge/systemd/smartelectric-api.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable smartelectric-api
sudo systemctl start smartelectric-api
```