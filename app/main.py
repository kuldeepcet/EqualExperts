"""FastAPI application that returns a GitHub user's public gists."""

import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import FastAPI, Path, Query, Request
from fastapi.responses import JSONResponse

from app.github_client import (
    GitHubClient,
    GitHubTimeoutError,
    GitHubUnavailableError,
    RateLimitError,
    UserNotFoundError,
    build_http_client,
)
from app.models import ErrorResponse, Gist, HealthResponse

USERNAME_PATTERN = re.compile(
    r"^[a-zA-Z0-9](?:[a-zA-Z0-9]|-(?=[a-zA-Z0-9])){0,38}$"
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create the shared GitHub HTTP client on startup and close it on shutdown."""
    http_client = build_http_client()
    app.state.github_client = GitHubClient(http_client)
    try:
        yield
    finally:
        http_client.close()


app = FastAPI(
    title="GitHub Gist API",
    description="Returns the publicly available gists for a GitHub user.",
    lifespan=lifespan,
)


def validate_username(username: str) -> str | None:
    """Return an error message when the username is not a valid GitHub handle."""
    if USERNAME_PATTERN.fullmatch(username):
        return None
    return (
        "Username must be 1-39 characters and contain only letters, "
        "numbers, or single hyphens."
    )


def to_gist(item: dict[str, Any]) -> Gist:
    """Map a GitHub gist payload to the API response model."""
    files = item.get("files") or {}
    file_map = files if isinstance(files, dict) else {}
    size = sum(
        int(file_info.get("size") or 0)
        for file_info in file_map.values()
        if isinstance(file_info, dict)
    )
    return Gist(
        id=str(item.get("id", "")),
        description=item.get("description"),
        url=item.get("html_url") or item.get("url") or "",
        public=bool(item.get("public", True)),
        created_at=item.get("created_at"),
        updated_at=item.get("updated_at"),
        files=list(file_map.keys()),
        size=size,
    )


def error_response(status_code: int, error: str, message: str) -> JSONResponse:
    """Build a JSON error response with a stable error code."""
    return JSONResponse(
        status_code=status_code,
        content=ErrorResponse(error=error, message=message).model_dump(),
    )


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Return service health without calling GitHub."""
    return HealthResponse(status="ok")


@app.get("/{username}", response_model=list[Gist])
def list_user_gists(
    request: Request,
    username: Annotated[str, Path(description="GitHub username")],
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[Gist] | JSONResponse:
    """Return the public gists for a GitHub username."""
    validation_error = validate_username(username)
    if validation_error:
        return error_response(400, "invalid_username", validation_error)

    github_client: GitHubClient = request.app.state.github_client
    try:
        raw_gists = github_client.list_public_gists(username, page, per_page)
    except UserNotFoundError as exc:
        return error_response(404, "user_not_found", str(exc))
    except RateLimitError as exc:
        return error_response(429, "rate_limited", str(exc))
    except GitHubTimeoutError as exc:
        return error_response(504, "github_timeout", str(exc))
    except GitHubUnavailableError as exc:
        return error_response(502, "github_unavailable", str(exc))

    return [to_gist(item) for item in raw_gists]
