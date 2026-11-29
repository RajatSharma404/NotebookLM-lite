import html
import ipaddress
import re
import socket
from collections.abc import Iterable
from urllib.parse import parse_qs, urljoin, urlparse

import httpcore
import httpcore._backends.sync
import httpx
from youtube_transcript_api import (
    CouldNotRetrieveTranscript,
    NoTranscriptFound,
    TranscriptsDisabled,
    YouTubeTranscriptApi,
    YouTubeTranscriptApiException,
)

MAX_REDIRECT_HOPS = 5
MAX_WEB_RESPONSE_BYTES = 10 * 1024 * 1024  # 10 MB


def _validate_ip_address(ip_str: str) -> None:
    """Validates a single resolved IP address, failing closed on any parse error."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError as err:
        raise ValueError(f"Access to invalid IP address '{ip_str}' is prohibited.") from err

    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        _validate_ip_address(str(ip_obj.ipv4_mapped))

    if (
        ip_obj.is_loopback
        or ip_obj.is_private
        or ip_obj.is_link_local
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
        or ip_obj.is_multicast
    ):
        raise ValueError(f"Access to private/local address '{ip_str}' is prohibited.")


def validate_public_url(url_str: str) -> None:
    """
    Validates that a URL is a valid public HTTP/HTTPS URL and prevents SSRF attacks
    by rejecting private networks, loopbacks, link-local, multicast, and reserved IP addresses.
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

    # Resolve hostname to check for private/loopback/multicast IP address
    try:
        addr_info = socket.getaddrinfo(hostname, None)
    except socket.gaierror as e:
        raise ValueError(f"Could not resolve host '{hostname}': {e}")

    if not addr_info:
        raise ValueError(f"Could not resolve host '{hostname}'.")

    for item in addr_info:
        _validate_ip_address(item[4][0])


class _SSRFSafeSyncBackend(httpcore.SyncBackend):
    """Network backend that validates resolved IPs once and connects directly without re-resolving DNS."""

    def connect_tcp(
        self,
        host: str,
        port: int,
        timeout: float | None = None,
        local_address: str | None = None,
        socket_options: Iterable[tuple[int, int, int | bytes]] | None = None,
    ) -> httpcore.NetworkStream:
        try:
            addr_info = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
        except socket.gaierror as err:
            raise httpcore.ConnectError(f"Could not resolve host '{host}': {err}") from err

        if not addr_info:
            raise httpcore.ConnectError(f"Could not resolve host '{host}'.")

        for item in addr_info:
            _validate_ip_address(item[4][0])

        last_err: OSError | None = None
        for family, socktype, proto, _canonname, sockaddr in addr_info:
            sock: socket.socket | None = None
            try:
                sock = socket.socket(family, socktype, proto)
                if timeout is not None:
                    sock.settimeout(timeout)
                if local_address is not None:
                    sock.bind((local_address, 0))
                if socket_options is not None:
                    for option in socket_options:
                        sock.setsockopt(*option)
                sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                sock.connect(sockaddr)
                return httpcore._backends.sync.SyncStream(sock)
            except TimeoutError as err:
                if sock is not None:
                    sock.close()
                last_err = err
            except OSError as err:
                if sock is not None:
                    sock.close()
                last_err = err

        if isinstance(last_err, TimeoutError):
            raise httpcore.ConnectTimeout(str(last_err)) from last_err
        raise httpcore.ConnectError(str(last_err or f"Failed to connect to {host}:{port}"))


class _SSRFSafeTransport(httpx.HTTPTransport):
    """HTTPTransport that blocks env proxy overrides and pins DNS resolution per connection."""

    def __init__(self) -> None:
        super().__init__(trust_env=False)
        self._pool._network_backend = _SSRFSafeSyncBackend()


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


def _read_bounded_response_text(resp: httpx.Response) -> str:
    """Reads an HTTP response stream up to MAX_WEB_RESPONSE_BYTES and decodes text."""
    content_length_hdr = resp.headers.get("content-length")
    if content_length_hdr:
        try:
            if int(content_length_hdr) > MAX_WEB_RESPONSE_BYTES:
                raise ValueError(
                    f"Response body exceeds maximum allowed size of {MAX_WEB_RESPONSE_BYTES} bytes."
                )
        except ValueError as err:
            if "Response body exceeds" in str(err):
                raise

    chunks: list[bytes] = []
    total_bytes = 0
    for chunk in resp.iter_bytes(chunk_size=65536):
        total_bytes += len(chunk)
        if total_bytes > MAX_WEB_RESPONSE_BYTES:
            raise ValueError(
                f"Response body exceeds maximum allowed size of {MAX_WEB_RESPONSE_BYTES} bytes."
            )
        chunks.append(chunk)

    encoding = resp.encoding or "utf-8"
    return b"".join(chunks).decode(encoding, errors="replace")


def fetch_web_article(url_str: str, custom_title: str | None = None) -> tuple[str, str]:
    """
    Fetches a web article securely, parses readable content, and returns (title, markdown).
    Disables automatic redirects and validates every redirect hop against SSRF rules.
    """
    current_url = url_str.strip()
    validate_public_url(current_url)

    headers = {
        "User-Agent": "NotebookLM-Lite/1.0 (Research & Education Assistant; +https://github.com/google/notebooklm)",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
    }

    content_type = ""
    response_text = ""

    try:
        with httpx.Client(
            timeout=15.0,
            follow_redirects=False,
            headers=headers,
            transport=_SSRFSafeTransport(),
        ) as client:
            for hop in range(MAX_REDIRECT_HOPS + 1):
                validate_public_url(current_url)
                with client.stream("GET", current_url) as resp:
                    if resp.is_redirect:
                        location = resp.headers.get("location")
                        if not location:
                            raise ValueError("Redirect response missing Location header.")
                        if hop >= MAX_REDIRECT_HOPS:
                            raise ValueError(
                                f"Too many redirects (exceeded {MAX_REDIRECT_HOPS} hops)."
                            )
                        current_url = urljoin(current_url, location)
                        validate_public_url(current_url)
                        continue

                    resp.raise_for_status()

                    content_type = resp.headers.get("content-type", "").lower()
                    is_html = "text/html" in content_type or "application/xhtml" in content_type
                    is_plain = "text/plain" in content_type or "text/markdown" in content_type
                    if not is_html and not is_plain:
                        raise ValueError(f"Target URL returned non-HTML content type: '{content_type}'")

                    response_text = _read_bounded_response_text(resp)
                    break
    except httpx.HTTPStatusError as e:
        raise ValueError(f"HTTP error {e.response.status_code} while fetching URL.")
    except httpx.RequestError as e:
        raise ValueError(f"Failed to fetch webpage: {e}")

    if "text/plain" in content_type or "text/markdown" in content_type:
        title = (
            custom_title.strip()
            if custom_title and custom_title.strip()
            else (urlparse(current_url).path.split("/")[-1] or "Web Document")
        )
        return title, f"# {title}\n\n*Source: [{current_url}]({current_url})*\n\n{response_text}"

    extracted_title, markdown_content = clean_html_to_markdown(response_text, current_url)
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
        oembed_url = "https://www.youtube.com/oembed"
        with httpx.Client(timeout=5.0, follow_redirects=False, transport=_SSRFSafeTransport()) as client:
            resp = client.get(
                oembed_url,
                params={"url": f"https://www.youtube.com/watch?v={video_id}", "format": "json"},
            )
            if resp.status_code == 200:
                data = resp.json()
                video_title = data.get("title", video_title)
    except Exception:
        pass

    final_title = custom_title.strip() if custom_title and custom_title.strip() else video_title

    # 2. Fetch transcript via youtube_transcript_api
    try:
        api = YouTubeTranscriptApi()
        try:
            fetched_transcript = api.fetch(video_id, languages=("en", "en-US", "en-GB"))
        except NoTranscriptFound:
            transcript_list = api.list(video_id)
            fallback_transcript = next(iter(transcript_list), None)
            if fallback_transcript is None:
                raise
            fetched_transcript = fallback_transcript.fetch()
    except (TranscriptsDisabled, NoTranscriptFound, CouldNotRetrieveTranscript, YouTubeTranscriptApiException) as e:
        raise ValueError(f"Could not retrieve captions/transcript for this video: {e}")
    except Exception as e:
        raise ValueError(f"Transcript fetch failed: {e}")

    # 3. Format transcript into timestamped sections (~45 second intervals)
    formatted_sections: list[str] = []
    current_section_time = 0.0
    current_lines: list[str] = []

    for snippet in fetched_transcript:
        start_time = float(snippet.start)
        text = snippet.text.strip()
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
