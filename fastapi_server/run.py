#!/usr/bin/env python3
"""
SmartElectric FastAPI Server - Development Runner
Run this file to start the development server.
Usage: python run.py
"""

import uvicorn


def main():
    """Start the development server with hot-reload."""
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
        access_log=True,
    )


if __name__ == "__main__":
    main()