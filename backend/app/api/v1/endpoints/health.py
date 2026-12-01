from fastapi import APIRouter
from backend.app.schemas.health import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse, tags=["Health"])
def health_check() -> HealthResponse:
    """Return API health status and service identity."""
    return HealthResponse(
        status="ok",
        service="Return Shield API",
        version="v1",
    )
