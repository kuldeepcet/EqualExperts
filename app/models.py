"""Response models returned by the gist API."""

from pydantic import BaseModel, Field


class Gist(BaseModel):
    """Formatted public gist returned to API clients."""

    id: str
    description: str | None = None
    url: str
    public: bool = True
    created_at: str | None = None
    updated_at: str | None = None
    files: list[str] = Field(default_factory=list)
    size: int = 0


class ErrorResponse(BaseModel):
    """Standard error payload with a machine-readable code and message."""

    error: str
    message: str


class HealthResponse(BaseModel):
    """Health-check payload used by container probes."""

    status: str
