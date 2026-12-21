"""Health check response schemas."""

from datetime import datetime

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Service liveness and mode transparency payload."""

    status: str
    service: str
    version: str
    environment: str
    ai_mode: str
    demo_mode: bool
    database_configured: bool
    timestamp: datetime


class DatabaseHealthResponse(BaseModel):
    """Database connectivity check payload (never leaks credentials)."""

    status: str
    dialect: str
    message: str
    timestamp: datetime
