"""Tests for Docker configuration files."""

from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent


def test_dockerfile_exists_and_exposes_port_8103():
    dockerfile = PROJECT_ROOT / "Dockerfile"
    assert dockerfile.exists(), "Dockerfile should exist"

    content = dockerfile.read_text(encoding="utf-8")

    # Core base image + healthcheck curl install
    assert "FROM python:3.12-slim" in content
    assert "apt-get install -y curl" in content

    # Port + healthcheck must target 8103
    assert "EXPOSE 8103" in content
    assert "http://localhost:8103/" in content


def test_docker_compose_exists_and_uses_giga_network_and_volume_mount():
    compose = PROJECT_ROOT / "docker-compose.yml"
    assert compose.exists(), "docker-compose.yml should exist"

    content = compose.read_text(encoding="utf-8")

    # Service naming + port mapping
    assert "app-store-reviews:" in content
    assert "container_name: app-store-reviews" in content
    assert "\"8103:8103\"" in content

    # Data persistence
    assert "./data:/app/data" in content

    # External network
    assert "giga-network" in content
    assert "external: true" in content
