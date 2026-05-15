"""Crawler for https://youth.scnu.edu.cn/ announcement pages."""

from __future__ import annotations

import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import requests

from .filters import filter_notice_items, keep_by_basic_filters, normalize_keywords
from .http import create_session, fetch_text
from .models import NoticeItem
from .parsers import parse_notice_detail, parse_notice_list
from .state import dedupe_notices, fingerprint_notice

YOUTH_SOURCE_NAME = "共青团华南师范大学委员会"
YOUTH_ANNOUNCE_URL = "https://youth.scnu.edu.cn/announce/"


def _now_iso() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def _page_url(page_no: int) -> str:
    if page_no <= 1:
        return YOUTH_ANNOUNCE_URL
    return f"{YOUTH_ANNOUNCE_URL}{page_no}.html"


def _passes_since(publish_time: str, since: Optional[str]) -> bool:
    if not since or not publish_time:
        return True
    return publish_time >= since


def fetch_youth_announcements(
    max_pages: int = 3,
    since: str | None = None,
    fetch_detail: bool = True,
    include_keywords: list[str] | None = None,
    exclude_keywords: list[str] | None = None,
    notice_only: bool = False,
    drop_undated: bool = False,
    max_items: int = 0,
    session: Optional[requests.Session] = None,
    sleep_seconds: float = 0.5,
) -> dict:
    """Fetch SCNU Youth League announcements.

    Args:
        max_pages: Number of list pages to crawl.
        since: Optional lower bound for publish_time, formatted as YYYY-MM-DD.
        fetch_detail: Whether to fetch each detail page content and attachments.
        include_keywords: Keep items containing any keyword in title/content.
        exclude_keywords: Drop items containing any keyword in title/content.
        notice_only: Keep only notice-like titles.
        drop_undated: Drop items without publish_time when since is used.
        max_items: Maximum number of items in the final result. 0 means no cap.
        session: Optional requests session.
        sleep_seconds: Polite delay between detail requests.

    Returns:
        A JSON-serializable dict with normalized notice items.
    """
    session = session or create_session()
    include_keywords = normalize_keywords(include_keywords)
    exclude_keywords = normalize_keywords(exclude_keywords)
    notices: list[NoticeItem] = []
    errors: list[dict] = []

    for page_no in range(1, max(1, max_pages) + 1):
        list_url = _page_url(page_no)
        try:
            list_html = fetch_text(list_url, session=session)
        except Exception as exc:  # noqa: BLE001 - keep crawling other pages
            errors.append({"url": list_url, "error": str(exc)})
            continue

        list_items = parse_notice_list(list_html, list_url)
        list_items = [
            item
            for item in list_items
            if "/announce/" in item["url"]
            and item["url"].rstrip("/") != YOUTH_ANNOUNCE_URL.rstrip("/")
            and item["url"].lower().endswith((".html", ".htm", ".shtml"))
        ]
        if not list_items and page_no > 1:
            break

        for item in list_items:
            publish_time = item.get("publish_time", "")
            title = item["title"]
            url = item["url"]

            if not _passes_since(publish_time, since):
                continue
            if not keep_by_basic_filters(
                title,
                publish_time=publish_time,
                since=since,
                include_keywords=None if fetch_detail else include_keywords,
                exclude_keywords=exclude_keywords,
                notice_only=notice_only,
                drop_undated=drop_undated,
            ):
                continue

            content = ""
            attachments = []

            if fetch_detail:
                try:
                    detail_html = fetch_text(url, session=session)
                    detail = parse_notice_detail(
                        detail_html,
                        url,
                        fallback_title=title,
                        fallback_publish_time=publish_time,
                    )
                    title = detail["title"] or title
                    publish_time = detail["publish_time"] or publish_time
                    content = detail["content"]
                    attachments = detail["attachments"]
                    if sleep_seconds > 0:
                        time.sleep(sleep_seconds)
                except Exception as exc:  # noqa: BLE001
                    errors.append({"url": url, "error": str(exc)})

            notices.append(
                NoticeItem(
                    id=fingerprint_notice(title, publish_time, url),
                    source_name=YOUTH_SOURCE_NAME,
                    source_url=list_url,
                    title=title,
                    url=url,
                    publish_time=publish_time,
                    content=content,
                    attachments=attachments,
                    tags=["团委", "通知公告"],
                    priority=80,
                )
            )

    notices = filter_notice_items(
        dedupe_notices(notices),
        since=since,
        include_keywords=include_keywords,
        exclude_keywords=exclude_keywords,
        notice_only=notice_only,
        drop_undated=drop_undated,
        max_items=max_items,
    )
    return {
        "source": "scnu_youth",
        "source_name": YOUTH_SOURCE_NAME,
        "source_url": YOUTH_ANNOUNCE_URL,
        "count": len(notices),
        "fetched_at": _now_iso(),
        "filters": {
            "since": since,
            "include_keywords": include_keywords,
            "exclude_keywords": exclude_keywords,
            "notice_only": notice_only,
            "drop_undated": drop_undated,
            "max_items": max_items,
        },
        "items": [item.to_dict() for item in notices],
        "errors": errors,
    }


def main() -> None:
    """Small manual entrypoint for module execution."""
    import argparse
    import json

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="抓取华师共青团通知公告")
    parser.add_argument("--max-pages", type=int, default=3, help="最多抓取列表页数")
    parser.add_argument("--since", type=str, help="只保留该日期及之后的通知，格式 YYYY-MM-DD")
    parser.add_argument("--include-keyword", action="append", dest="include_keywords", help="只保留包含该关键词的条目，可重复传入")
    parser.add_argument("--exclude-keyword", action="append", dest="exclude_keywords", help="排除包含该关键词的条目，可重复传入")
    parser.add_argument("--notice-only", action="store_true", help="只保留标题更像通知/公告/报名/考试等事项的条目")
    parser.add_argument("--drop-undated", action="store_true", help="配合 --since 使用时丢弃无发布时间条目")
    parser.add_argument("--max-items", type=int, default=0, help="最多输出条数，0=不限制")
    parser.add_argument("--no-detail", action="store_true", help="只抓列表，不抓详情正文")
    parser.add_argument("--output", "-o", type=str, help="输出 JSON 文件路径，默认 stdout")
    parser.add_argument("--compact", action="store_true", help="紧凑 JSON 输出")
    args = parser.parse_args()

    result = fetch_youth_announcements(
        max_pages=args.max_pages,
        since=args.since,
        fetch_detail=not args.no_detail,
        include_keywords=args.include_keywords,
        exclude_keywords=args.exclude_keywords,
        notice_only=args.notice_only,
        drop_undated=args.drop_undated,
        max_items=args.max_items,
    )
    print(f"[INFO] 抓取到 {result['count']} 条校团委通知", file=sys.stderr)

    json_text = json.dumps(result, ensure_ascii=False, indent=None if args.compact else 2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(json_text)
        print(f"[INFO] 已写入 {args.output}", file=sys.stderr)
    else:
        print(json_text)


if __name__ == "__main__":
    main()
