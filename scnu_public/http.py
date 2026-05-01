"""HTTP helpers shared by crawlers."""

from __future__ import annotations

import time
from typing import Optional

import requests

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


def create_session() -> requests.Session:
    """Create a requests session with browser-like headers."""
    session = requests.Session()
    session.headers.update(DEFAULT_HEADERS)
    return session


def fetch_text(
    url: str,
    session: Optional[requests.Session] = None,
    timeout: int = 20,
    retries: int = 2,
    sleep_seconds: float = 0.8,
) -> str:
    """Fetch HTML text with retries and Chinese encoding handling."""
    session = session or create_session()
    last_exc: Exception | None = None

    for attempt in range(retries + 1):
        try:
            resp = session.get(url, timeout=timeout)
            resp.raise_for_status()
            if not resp.encoding or resp.encoding.lower() == "iso-8859-1":
                resp.encoding = resp.apparent_encoding or "utf-8"
            return resp.text
        except Exception as exc:  # noqa: BLE001 - caller gets the last failure
            last_exc = exc
            if attempt < retries:
                time.sleep(sleep_seconds)

    raise RuntimeError(f"failed to fetch {url}: {last_exc}") from last_exc
