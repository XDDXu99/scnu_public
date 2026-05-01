"""State and de-duplication helpers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .models import NoticeItem


def fingerprint_notice(title: str, publish_time: str, url: str) -> str:
    """Create a stable SHA1 fingerprint for a notice."""
    raw = "|".join([title.strip(), publish_time.strip(), url.strip()])
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


def dedupe_notices(items: list[NoticeItem]) -> list[NoticeItem]:
    """Remove duplicate notices while preserving order."""
    seen: set[str] = set()
    seen_urls: set[str] = set()
    output: list[NoticeItem] = []

    for item in items:
        key = item.id or fingerprint_notice(item.title, item.publish_time, item.url)
        url_key = item.url.rstrip("/")
        if key in seen or url_key in seen_urls:
            continue
        seen.add(key)
        seen_urls.add(url_key)
        output.append(item)

    return output


def load_seen(path: str | Path) -> set[str]:
    """Load a JSON state file containing seen notice ids."""
    state_path = Path(path)
    if not state_path.exists():
        return set()
    data = json.loads(state_path.read_text(encoding="utf-8"))
    return set(data.get("seen_ids", []))


def save_seen(path: str | Path, seen_ids: set[str]) -> None:
    """Save seen notice ids to a JSON state file."""
    state_path = Path(path)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps({"seen_ids": sorted(seen_ids)}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
