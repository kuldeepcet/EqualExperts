"""API tests for health, gist listing, validation, and GitHub error mapping."""

import os
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

GITHUB_GISTS_URL = "https://api.github.com/users/{username}/gists"


def test_health_returns_ok(client: TestClient) -> None:
    """Return 200 from /health without calling GitHub."""
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@respx.mock
def test_octocat_returns_gist_list(
    client: TestClient,
    octocat_gists: list[dict[str, Any]],
) -> None:
    """Return a formatted gist list for octocat using a mocked GitHub response."""
    route = respx.get(GITHUB_GISTS_URL.format(username="octocat")).mock(
        return_value=httpx.Response(200, json=octocat_gists)
    )

    response = client.get("/octocat")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) == 2
    assert body[0]["id"] == "6cad326836d38bd3a7ae"
    assert body[0]["url"] == "https://gist.github.com/octocat/6cad326836d38bd3a7ae"
    assert body[0]["files"] == ["hello_world.rb"]
    assert body[0]["size"] == 175
    assert route.called
    assert route.calls.last.request.url.params["page"] == "1"
    assert route.calls.last.request.url.params["per_page"] == "30"


@respx.mock
def test_user_with_no_public_gists_returns_empty_list(client: TestClient) -> None:
    """Return 200 and an empty list when GitHub reports no public gists."""
    respx.get(GITHUB_GISTS_URL.format(username="octocat")).mock(
        return_value=httpx.Response(200, json=[])
    )

    response = client.get("/octocat")

    assert response.status_code == 200
    assert response.json() == []


@respx.mock
def test_unknown_user_returns_404(client: TestClient) -> None:
    """Return 404 when GitHub says the requested user does not exist."""
    respx.get(GITHUB_GISTS_URL.format(username="missing-user")).mock(
        return_value=httpx.Response(404, json={"message": "Not Found"})
    )

    response = client.get("/missing-user")

    assert response.status_code == 404
    assert response.json()["error"] == "user_not_found"


@respx.mock
def test_invalid_username_returns_400_without_calling_github(
    client: TestClient,
) -> None:
    """Reject an invalid username with 400 and do not call GitHub."""
    route = respx.get(url__regex=r"https://api\.github\.com/users/.*/gists")

    response = client.get("/octo%20cat")

    assert response.status_code == 400
    assert response.json()["error"] == "invalid_username"
    assert not route.called


@respx.mock
def test_github_timeout_returns_504(client: TestClient) -> None:
    """Return 504 when the GitHub API request times out."""
    respx.get(GITHUB_GISTS_URL.format(username="octocat")).mock(
        side_effect=httpx.TimeoutException("timed out")
    )

    response = client.get("/octocat")

    assert response.status_code == 504
    assert response.json()["error"] == "github_timeout"


@respx.mock
def test_github_server_error_returns_502(client: TestClient) -> None:
    """Return 502 when GitHub responds with a server error."""
    respx.get(GITHUB_GISTS_URL.format(username="octocat")).mock(
        return_value=httpx.Response(500, json={"message": "boom"})
    )

    response = client.get("/octocat")

    assert response.status_code == 502
    assert response.json()["error"] == "github_unavailable"


@respx.mock
def test_github_rate_limit_returns_429(client: TestClient) -> None:
    """Return 429 when GitHub reports that the rate limit is exhausted."""
    respx.get(GITHUB_GISTS_URL.format(username="octocat")).mock(
        return_value=httpx.Response(
            403,
            json={"message": "API rate limit exceeded"},
            headers={"X-RateLimit-Remaining": "0"},
        )
    )

    response = client.get("/octocat")

    assert response.status_code == 429
    assert response.json()["error"] == "rate_limited"


@respx.mock
def test_pagination_query_params_are_forwarded(
    client: TestClient,
    octocat_gists: list[dict[str, Any]],
) -> None:
    """Forward page and per_page query parameters to the GitHub API."""
    route = respx.get(GITHUB_GISTS_URL.format(username="octocat")).mock(
        return_value=httpx.Response(200, json=octocat_gists)
    )

    response = client.get("/octocat", params={"page": 2, "per_page": 10})

    assert response.status_code == 200
    assert route.calls.last.request.url.params["page"] == "2"
    assert route.calls.last.request.url.params["per_page"] == "10"


def test_invalid_pagination_returns_422(client: TestClient) -> None:
    """Return 422 when per_page is greater than GitHub's maximum of 100."""
    response = client.get("/octocat", params={"per_page": 101})

    assert response.status_code == 422


@pytest.mark.skipif(
    os.getenv("RUN_LIVE_TESTS") != "1",
    reason="Set RUN_LIVE_TESTS=1 to hit the real GitHub API",
)
def test_live_octocat_returns_gists(client: TestClient) -> None:
    """Call the real GitHub API for octocat when RUN_LIVE_TESTS=1."""
    response = client.get("/octocat")

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert len(body) >= 1
    assert "id" in body[0]
    assert "url" in body[0]
    assert "files" in body[0]
    assert "size" in body[0]
