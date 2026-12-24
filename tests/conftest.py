"""Shared pytest fixtures for the gist API tests."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.main import app

FIXTURES_DIR = Path(__file__).parent / "fixtures"


@pytest.fixture
def client() -> Iterator[TestClient]:
    """Start the FastAPI app and return a test HTTP client."""
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def octocat_gists() -> list[dict[str, Any]]:
    """Load the sample octocat gist payload used by mocked GitHub tests."""
    fixture_path = FIXTURES_DIR / "octocat_gists.json"
    return json.loads(fixture_path.read_text(encoding="utf-8"))
