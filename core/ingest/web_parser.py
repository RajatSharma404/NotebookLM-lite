import html
import ipaddress
import re
import socket
from urllib.parse import parse_qs, urlparse

import httpx
from youtube_transcript_api import (
    CouldNotRetrieveTranscript,
    NoTranscriptFound,
    TranscriptsDisabled,
    YouTubeTranscriptApi,
)


def validate_public_url(url_str: str) -> None:
    """
    Validates that a URL is a valid public HTTP/HTTPS URL and prevents SSRF attacks
    by rejecting private networks, loopbacks, link-local, and reserved IP addresses.
    """
    parsed = urlparse(url_str.strip())
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("URL scheme must be http or https.")

    hostname = parsed.hostname
    if not hostname:
        raise ValueError("Invalid URL: missing hostname.")

    hostname_lower = hostname.lower()
    if hostname_lower in {"localhost", "127.0.0.1", "::1"} or hostname_lower.endswith(
        (".localhost", ".local", ".internal")
    ):
        raise ValueError(f"Access to private or local host '{hostname}' is prohibited.")

    # Resolve hostname to check for private/loopback IP address
    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise ValueError(f"Could not resolve host '{hostname}': {e}")

    for item in addr_info:
        ip_str = item[4][0]
        try:
            ip_obj = ipaddress.ip_address(ip_str)
            if (
                ip_obj.is_loopback
                or ip_obj.is_private
                or ip_obj.is_link_local
                or ip_obj.is_reserved
                or ip_obj.is_unspecified
            ):
                raise ValueError(f"Access to private/local address '{ip_str}' is prohibited.")
        except ValueError as err:
            if "Access to private/local" in str(err):
                raise
            # If not a valid standard IP string, continue
            continue


def clean_html_to_markdown(html_text: str, source_url: str) -> tuple[str, str]:
    """
    Strips scripts, styles, navigations, footers and extracts title and readable article text.
    """
    # 1. Extract title
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html_text, re.IGNORECASE | re.DOTALL)
    extracted_title = ""
    if title_match:
        extracted_title = html.unescape(title_match.group(1)).strip()
        # Clean standard suffixes like " | Wikipedia", " - SiteName"
        extracted_title = re.sub(r"\s*[-|\u2013]\s*[^-\|\u2013]+$", "", extracted_title).strip()

    # 2. Remove script, style, nav, footer, header, aside, form tags
    clean = re.sub(
        r"<(script|style|nav|footer|header|aside|form|svg|noscript)[^>]*>.*?</\1>",
        "",
        html_text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    # 3. Prefer content inside <article> or <main> if available
    main_match = re.search(r"<(article|main)[^>]*>(.*?)</\1>", clean, re.IGNORECASE | re.DOTALL)
    if main_match:
        clean = main_match.group(2)

    # 4. Convert headers to markdown
    for level in range(6, 0, -1):
        clean = re.sub(
            rf"<h{level}[^>]*>(.*?)</h{level}>",
            lambda m, lvl=level: f"\n\n{'#' * lvl} {html.unescape(m.group(1)).strip()}\n\n",
            clean,
            flags=re.IGNORECASE | re.DOTALL,
        )

    # 5. Convert paragraphs and line breaks
    clean = re.sub(r"<p[^>]*>(.*?)</p>", lambda m: f"\n\n{html.unescape(m.group(1)).strip()}\n\n", clean, flags=re.IGNORECASE | re.DOTALL)
    clean = re.sub(r"<br\s*/?>", "\n", clean, flags=re.IGNORECASE)
    clean = re.sub(r"<li[^>]*>(.*?)</li>", lambda m: f"\n* {html.unescape(m.group(1)).strip()}", clean, flags=re.IGNORECASE | re.DOTALL)

    # 6. Strip remaining HTML tags
    clean = re.sub(r"<[^>]+>", " ", clean)
    clean = html.unescape(clean)

    # 7. Normalize whitespace while preserving markdown headers and paragraph breaks
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in clean.split("\n")]
    paragraphs = []
    buffer = []
    for line in lines:
        if line:
            buffer.append(line)
        elif buffer:
            paragraphs.append(" ".join(buffer))
            buffer = []
    if buffer:
        paragraphs.append(" ".join(buffer))

    body_text = "\n\n".join(paragraphs).strip()
    if not body_text:
        body_text = "No readable text content could be extracted from this webpage."

    markdown = f"# {extracted_title or 'Imported Web Article'}\n\n*Source: [{source_url}]({source_url})*\n\n{body_text}"
    return (extracted_title or "Web Article", markdown)


def fetch_web_article(url_str: str, custom_title: str | None = None) -> tuple[str, str]:
    """
    Fetches a web article securely, parses readable content, and returns (title, markdown).
    """
    validate_public_url(url_str)

    headers = {
        "User-Agent": "NotebookLM-Lite/1.0 (Research & Education Assistant; +https://github.com/google/notebooklm)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    try:
        with httpx.Client(timeout=15.0, follow_redirects=True, headers=headers) as client:
            resp = client.get(url_str)
            resp.raise_for_status()

            # Ensure response is HTML
            content_type = resp.headers.get("content-type", "").lower()
            if "text/html" not in content_type and "application/xhtml" not in content_type:
                # If plain text or markdown, return raw
                if "text/plain" in content_type or "text/markdown" in content_type:
                    title = custom_title or urlparse(url_str).path.split("/")[-1] or "Web Document"
                    return title, f"# {title}\n\n*Source: [{url_str}]({url_str})*\n\n{resp.text}"
                raise ValueError(f"Target URL returned non-HTML content type: '{content_type}'")

            html_content = resp.text
    except httpx.HTTPStatusError as e:
        raise ValueError(f"HTTP error {e.response.status_code} while fetching URL.")
    except httpx.RequestError as e:
        raise ValueError(f"Failed to fetch webpage: {e}")

    extracted_title, markdown_content = clean_html_to_markdown(html_content, url_str)
    final_title = custom_title.strip() if custom_title and custom_title.strip() else extracted_title
    return (final_title, markdown_content)


def extract_youtube_video_id(url_str: str) -> str:
    """
    Extracts the 11-character YouTube video ID from various YouTube URL patterns.
    """
    parsed = urlparse(url_str.strip())
    hostname = (parsed.hostname or "").lower()

    if "youtube.com" in hostname:
        if parsed.path == "/watch":
            qs = parse_qs(parsed.query)
            if qs.get("v"):
                return qs["v"][0]
        elif parsed.path.startswith(("/embed/", "/v/", "/shorts/")):
            parts = parsed.path.strip("/").split("/")
            if len(parts) >= 2:
                return parts[1]
    elif "youtu.be" in hostname:
        parts = parsed.path.strip("/").split("/")
        if parts and parts[0]:
            return parts[0]

    # Regex fallback
    match = re.search(r"(?:v=|\/embed\/|\/shorts\/|youtu\.be\/)([a-zA-Z0-9_-]{11})", url_str)
    if match:
        return match.group(1)

    raise ValueError("Invalid YouTube URL: could not locate video ID.")


def fetch_youtube_transcript(url_str: str, custom_title: str | None = None) -> tuple[str, str]:
    """
    Fetches video metadata and captions/transcript from YouTube and returns (title, markdown).
    """
    video_id = extract_youtube_video_id(url_str)

    # 1. Fetch title via YouTube oEmbed API
    video_title = f"YouTube Video ({video_id})"
    try:
        oembed_url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={video_id}&format=json"
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(oembed_url)
            if resp.status_code == 200:
                data = resp.json()
                video_title = data.get("title", video_title)
    except Exception:
        pass

    final_title = custom_title.strip() if custom_title and custom_title.strip() else video_title

    # 2. Fetch transcript via youtube_transcript_api
    try:
        api = YouTubeTranscriptApi()
        transcript_data = api.get_transcript(video_id)
    except (TranscriptsDisabled, NoTranscriptFound, CouldNotRetrieveTranscript) as e:
        raise ValueError(f"Could not retrieve captions/transcript for this video: {e}")
    except Exception as e:
        raise ValueError(f"Transcript fetch failed: {e}")

    # 3. Format transcript into timestamped sections (~45 second intervals)
    formatted_sections: list[str] = []
    current_section_time = 0.0
    current_lines: list[str] = []

    for entry in transcript_data:
        start_time = float(entry.get("start", 0.0))
        text = entry.get("text", "").strip()
        if not text:
            continue

        if not current_lines:
            current_section_time = start_time

        current_lines.append(text)

        # When we accumulate > 45 seconds or > 120 words, emit section
        if (start_time - current_section_time >= 45.0) or len(" ".join(current_lines).split()) >= 120:
            minutes = int(current_section_time // 60)
            seconds = int(current_section_time % 60)
            timestamp_tag = f"{minutes:02d}:{seconds:02d}"
            section_body = " ".join(current_lines)
            formatted_sections.append(f"### [{timestamp_tag}] Section\n\n{section_body}")
            current_lines = []

    if current_lines:
        minutes = int(current_section_time // 60)
        seconds = int(current_section_time % 60)
        timestamp_tag = f"{minutes:02d}:{seconds:02d}"
        section_body = " ".join(current_lines)
        formatted_sections.append(f"### [{timestamp_tag}] Section\n\n{section_body}")

    transcript_content = "\n\n".join(formatted_sections)

    markdown = (
        f"# {final_title}\n\n"
        f"*YouTube Video: [https://www.youtube.com/watch?v={video_id}](https://www.youtube.com/watch?v={video_id})*\n\n"
        f"## Video Transcript\n\n"
        f"{transcript_content}"
    )

    return (final_title, markdown)
