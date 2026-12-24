"""GitHub API client used to fetch a user's public gists."""

import os
from typing import Any

import httpx

GITHUB_API_BASE_URL = os.getenv("GITHUB_API_BASE_URL", "https://api.github.com").rstrip("/")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "").strip()
GITHUB_TIMEOUT_SECONDS = float(os.getenv("GITHUB_TIMEOUT_SECONDS", "5"))
USER_AGENT = "ee-gist-api"


class UserNotFoundError(Exception):
    """Raised when GitHub returns 404 for the requested username."""

    def __init__(self, username: str) -> None:
        super().__init__(f"GitHub user '{username}' was not found")


class RateLimitError(Exception):
    """Raised when GitHub reports that the API rate limit is exhausted."""

    def __init__(self) -> None:
        super().__init__("GitHub API rate limit exceeded")


class GitHubTimeoutError(Exception):
    """Raised when a GitHub API request times out."""

    def __init__(self) -> None:
        super().__init__("GitHub API request timed out")


class GitHubUnavailableError(Exception):
    """Raised when GitHub is unreachable or returns an unexpected response."""

    def __init__(self, message: str = "GitHub API is unavailable") -> None:
        super().__init__(message)


def build_http_client() -> httpx.Client:
    """Create a shared HTTP client with GitHub headers, optional token, and timeouts."""
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": USER_AGENT,
    }
    if GITHUB_TOKEN:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"

    return httpx.Client(
        base_url=GITHUB_API_BASE_URL,
        headers=headers,
        timeout=httpx.Timeout(GITHUB_TIMEOUT_SECONDS, connect=2.0),
        follow_redirects=True,
    )


class GitHubClient:
    """Fetches public gists for a GitHub user."""

    def __init__(self, http_client: httpx.Client) -> None:
        self._http_client = http_client

    def list_public_gists(
        self,
        username: str,
        page: int,
        per_page: int,
    ) -> list[dict[str, Any]]:
        """Return one page of public gists, or raise a mapped GitHub error."""
        try:
            response = self._http_client.get(
                f"/users/{username}/gists",
                params={"page": page, "per_page": per_page},
            )
        except httpx.TimeoutException as exc:
            raise GitHubTimeoutError() from exc
        except httpx.HTTPError as exc:
            raise GitHubUnavailableError() from exc

        if response.status_code == 404:
            raise UserNotFoundError(username)
        if _is_rate_limited(response):
            raise RateLimitError()
        if response.status_code >= 400:
            raise GitHubUnavailableError(
                f"GitHub API returned status {response.status_code}"
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise GitHubUnavailableError("GitHub API returned invalid JSON") from exc

        if not isinstance(payload, list):
            raise GitHubUnavailableError("GitHub API returned an unexpected payload")
        return payload


def _is_rate_limited(response: httpx.Response) -> bool:
    """Return True when GitHub indicates the caller has been rate limited."""
    if response.status_code == 429:
        return True
    if response.status_code != 403:
        return False
    if response.headers.get("X-RateLimit-Remaining") == "0":
        return True
    try:
        message = str(response.json().get("message", "")).lower()
    except ValueError:
        message = response.text.lower()
    return "rate limit" in message
