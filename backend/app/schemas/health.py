from typing import Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = Field(default="ok", description="Operational status of the API")
    service: str = Field(default="Return Shield API", description="Name of the service")
    version: Optional[str] = Field(default=None, description="API version identifier")
