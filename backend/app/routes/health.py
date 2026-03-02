from fastapi import APIRouter
from app.schemas.health import HealthResponse
from app.services.vector_db import is_healthy as qdrant_healthy

router = APIRouter(prefix="/api/v1/health", tags=["health"])


@router.get("", response_model=HealthResponse)
def health_check() -> HealthResponse:
    """Health endpoint — checks Qdrant connectivity."""
    qdrant_ok = qdrant_healthy()

    redis_ok = False
    try:
        import redis as redis_lib
        from app.config import get_settings
        settings = get_settings()
        if settings.enable_cache:
            r = redis_lib.from_url(settings.redis_url, socket_connect_timeout=1)
            r.ping()
            redis_ok = True
    except Exception:
        pass

    return HealthResponse(status="ok", qdrant=qdrant_ok, redis=redis_ok)
