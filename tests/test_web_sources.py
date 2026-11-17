from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from core.ingest.web_parser import (
    clean_html_to_markdown,
    extract_youtube_video_id,
    validate_public_url,
)


@pytest.mark.unit
def test_validate_public_url_ssrf_protection():
    # Loopback and private IP blocks
    with pytest.raises(ValueError, match="prohibited"):
        validate_public_url("http://127.0.0.1/admin")

    with pytest.raises(ValueError, match="prohibited"):
        validate_public_url("http://localhost:8000/api")

    # Unsupported schemes
    with pytest.raises(ValueError, match="scheme"):
        validate_public_url("ftp://example.com/file.txt")

    with pytest.raises(ValueError, match="scheme"):
        validate_public_url("file:///etc/passwd")


@pytest.mark.unit
def test_clean_html_to_markdown():
    sample_html = """
    <!DOCTYPE html>
    <html>
      <head>
        <title>Photosynthesis - Biology Encyclopedia</title>
        <script>alert('malicious')</script>
        <style>body { color: red; }</style>
      </head>
      <body>
        <nav><a href="/">Home</a></nav>
        <article>
          <h1>Understanding Photosynthesis</h1>
          <p>Photosynthesis is the process used by plants to convert light energy into chemical energy.</p>
          <h2>Light Reactions</h2>
          <p>These reactions take place in the thylakoid membranes.</p>
        </article>
        <footer>Copyright 2026</footer>
      </body>
    </html>
    """
    title, md = clean_html_to_markdown(sample_html, "https://example.com/photosynthesis")

    assert title == "Photosynthesis"
    assert "alert('malicious')" not in md
    assert "Copyright 2026" not in md
    assert "# Understanding Photosynthesis" in md
    assert "## Light Reactions" in md
    assert "convert light energy into chemical energy" in md


@pytest.mark.unit
def test_extract_youtube_video_id():
    # Watch query param
    assert extract_youtube_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    # youtu.be shortlink
    assert extract_youtube_video_id("https://youtu.be/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    # shorts
    assert extract_youtube_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    # embed
    assert extract_youtube_video_id("https://www.youtube.com/embed/dQw4w9WgXcQ") == "dQw4w9WgXcQ"

    with pytest.raises(ValueError, match="could not locate video ID"):
        extract_youtube_video_id("https://example.com/not-a-video")


@pytest.mark.unit
def test_api_import_url_source(client: TestClient):
    # 1. Create a notebook
    res_nb = client.post("/api/notebooks", json={"title": "Web Test Notebook"})
    assert res_nb.status_code == 201
    nb_id = res_nb.json()["id"]

    # 2. SSRF block test
    res_bad = client.post(
        f"/api/notebooks/{nb_id}/sources/url",
        json={"url": "http://127.0.0.1:8000/internal-data"}
    )
    assert res_bad.status_code == 400
    assert "prohibited" in res_bad.json()["detail"]

    # 3. Successful mocked web ingest
    with patch("api.routers.sources.fetch_web_article") as mock_fetch:
        mock_fetch.return_value = (
            "Quantum Computing Article",
            "# Quantum Computing Article\n\nQuantum superposition allows qubits to hold multiple states."
        )

        res_ok = client.post(
            f"/api/notebooks/{nb_id}/sources/url",
            json={"url": "https://example.com/quantum", "title": "Custom Quantum Title"}
        )
        assert res_ok.status_code == 201
        data = res_ok.json()
        assert data["file_type"] == "web"
        assert "Quantum" in data["filename"]
        assert data["token_count"] > 0


@pytest.mark.unit
def test_api_import_youtube_source(client: TestClient):
    # 1. Create a notebook
    res_nb = client.post("/api/notebooks", json={"title": "YouTube Test Notebook"})
    assert res_nb.status_code == 201
    nb_id = res_nb.json()["id"]

    # 2. Successful mocked YouTube ingest
    with patch("api.routers.sources.fetch_youtube_transcript") as mock_yt:
        mock_yt.return_value = (
            "Lecture 1 - Introduction to Deep Learning",
            "# Lecture 1\n\n### [00:00] Section\nWelcome everyone to CS231n."
        )

        res_ok = client.post(
            f"/api/notebooks/{nb_id}/sources/youtube",
            json={"url": "https://www.youtube.com/watch?v=vT1JzLTH4G4"}
        )
        assert res_ok.status_code == 201
        data = res_ok.json()
        assert data["file_type"] == "youtube"
        assert "Lecture 1" in data["filename"]
        assert data["token_count"] > 0
