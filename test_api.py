"""Tests for the App Store Reviews API."""

import pytest
from fastapi.testclient import TestClient

from api import app


@pytest.fixture
def client():
    return TestClient(app)


def test_health_check(client):
    """GET / returns status ok and correct service name."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "app-store-reviews"
    assert "timestamp" in data


def test_health_check_json_content_type(client):
    """GET / returns JSON content type."""
    response = client.get("/")
    assert "application/json" in response.headers["content-type"]
