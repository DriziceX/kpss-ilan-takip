"""Stdlib HTTP client with retry/backoff for flaky .gov.tr DNS and fast fail on 403/404."""

from __future__ import annotations

import socket
import time
import urllib.error
import urllib.request

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
    "Accept-Language": "tr-TR,tr;q=0.9,en-US;q=0.8,en;q=0.7",
}

NO_RETRY_STATUSES = {400, 401, 403, 404, 405, 406, 410}
RETRY_STATUSES = {408, 425, 429, 500, 502, 503, 504}


def polite_pause(seconds: float = 0.5) -> None:
    """Sleep briefly between requests to avoid hammering public portals."""
    if seconds > 0:
        time.sleep(seconds)


def fetch_bytes(
    url: str,
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
    retries: int = 4,
    backoff: float = 1.5,
) -> bytes:
    """Fetch raw bytes from URL with exponential backoff on DNS/network/5xx errors.

    Fails fast without retrying on HTTP 403/404 and similar permanent client errors.
    """
    merged_headers = dict(DEFAULT_HEADERS)
    if headers:
        merged_headers.update(headers)

    req = urllib.request.Request(url, headers=merged_headers)
    last_error: Exception | None = None
    attempts = max(1, retries)

    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            last_error = err
            if err.code in NO_RETRY_STATUSES:
                raise
            if err.code not in RETRY_STATUSES or attempt == attempts - 1:
                raise
        except (urllib.error.URLError, TimeoutError, socket.gaierror, OSError) as err:
            last_error = err
            if attempt == attempts - 1:
                raise
        time.sleep(backoff * (2 ** attempt))

    if last_error is not None:
        raise last_error
    raise RuntimeError(f"Beklenmeyen HTTP hatası: {url}")


def fetch_text(
    url: str,
    encoding: str = "utf-8",
    headers: dict[str, str] | None = None,
    timeout: float = 20.0,
    retries: int = 4,
    backoff: float = 1.5,
) -> str:
    """Fetch URL content and decode it with the specified encoding."""
    raw = fetch_bytes(
        url,
        headers=headers,
        timeout=timeout,
        retries=retries,
        backoff=backoff,
    )
    return raw.decode(encoding, errors="replace")
