"""Chinese date extraction helpers."""

from __future__ import annotations

import re
from datetime import date, datetime
from typing import Optional

DATE_PATTERNS = [
    re.compile(r"(?P<year>20\d{2})[-/.](?P<month>\d{1,2})[-/.](?P<day>\d{1,2})"),
    re.compile(r"(?P<year>20\d{2})\s*年\s*(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日?"),
    re.compile(r"(?P<month>\d{1,2})\s*月\s*(?P<day>\d{1,2})\s*日"),
]


def normalize_date_parts(year: int, month: int, day: int) -> str:
    """Return YYYY-MM-DD if date parts are valid, otherwise empty string."""
    try:
        return date(year, month, day).isoformat()
    except ValueError:
        return ""


def parse_publish_date(text: str, default_year: Optional[int] = None) -> str:
    """Extract the first date-like value from text and normalize it.

    Supported formats include:
    - 2026-04-27 / 2026.04.27 / 2026/04/27
    - 2026年4月27日
    - 4月27日, using default_year or current year
    """
    if not text:
        return ""

    default_year = default_year or datetime.now().year
    normalized = " ".join(text.split())

    for pattern in DATE_PATTERNS:
        match = pattern.search(normalized)
        if not match:
            continue
        groups = match.groupdict()
        year = int(groups.get("year") or default_year)
        month = int(groups["month"])
        day = int(groups["day"])
        value = normalize_date_parts(year, month, day)
        if value:
            return value

    return ""


def has_date(text: str) -> bool:
    """Return whether text contains a date-like value."""
    return bool(parse_publish_date(text))


def parse_date_from_url(url: str) -> str:
    """Extract YYYYMMDD or YYYY-MM-DD style dates embedded in a URL."""
    if not url:
        return ""

    compact = re.search(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(?!\d)", url)
    if compact:
        return normalize_date_parts(
            int(compact.group(1)),
            int(compact.group(2)),
            int(compact.group(3)),
        )

    return parse_publish_date(url)
