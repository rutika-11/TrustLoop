"""Health and readiness check endpoints."""

from datetime import datetime, timezone

from fastapi import APIRouter, Response, status

from app.core.config import get_settings
from app.db.session import check_db_connection
from app.schemas.health import DatabaseHealthResponse, HealthResponse

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", response_model=HealthResponse, summary="API liveness and mode status")
def health_check() -> HealthResponse:
    """Return service health along with transparent AI/demo/DB configuration flags."""
    settings = get_settings()
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        ai_mode=settings.ai_mode,
        demo_mode=settings.demo_mode,
        database_configured=settings.is_database_configured,
        timestamp=datetime.now(timezone.utc),
    )


@router.get(
    "/db",
    response_model=DatabaseHealthResponse,
    summary="PostgreSQL connectivity check",
)
def database_health_check(response: Response) -> DatabaseHealthResponse:
    """Probe the configured Neon PostgreSQL database without exposing credentials."""
    result = check_db_connection()
    if result["status"] != "connected":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return DatabaseHealthResponse(
        status=result["status"],
        dialect=result["dialect"],
        message=result["message"],
        timestamp=datetime.now(timezone.utc),
    )
