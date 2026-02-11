from pathlib import Path


def test_readme_exists_and_mentions_endpoints():
    readme = Path(__file__).parent / "README.md"
    assert readme.exists(), "README.md should exist at project root"

    content = readme.read_text(encoding="utf-8")

    # Core endpoints are part of the public contract.
    for endpoint in ("GET /", "POST /scrape", "GET /reviews/latest", "GET /reviews/stats"):
        assert endpoint in content

    # Should mention docker and port for deployment.
    assert "docker-compose" in content
    assert "8103" in content
