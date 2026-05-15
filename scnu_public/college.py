"""Crawler for computer-related SCNU college websites."""

from __future__ import annotations

import sys
import time
from datetime import datetime, timedelta, timezone
from typing import Optional

import requests

from .filters import filter_notice_items, keep_by_basic_filters, normalize_keywords
from .http import create_session, fetch_text
from .models import NoticeItem, Organization
from .org_directory import (
    DEFAULT_RELATED_KEYWORDS,
    ORG_DIRECTORY_URL,
    filter_related_organizations,
    parse_organization_links,
)
from .parsers import (
    extract_pagination_urls,
    extract_section_links,
    parse_notice_detail,
    parse_notice_list,
)
from .state import dedupe_notices, fingerprint_notice


def _now_iso() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def _priority_for_org(org: Organization) -> int:
    if "计算机" in org.name:
        return 90
    if "数据科学" in org.name or "人工智能" in org.name:
        return 84
    if "信息技术" in org.name:
        return 76
    return 65


def _collect_section_page_urls(
    section_url: str,
    first_html: str,
    max_pages: int,
) -> list[str]:
    """Collect section page URLs from visible pagination links."""
    urls = extract_pagination_urls(first_html, section_url, max_pages=max_pages)
    return urls[: max(1, max_pages)]


def _fetch_section_notices(
    org: Organization,
    section: dict,
    session: requests.Session,
    max_pages_per_org: int,
    fetch_detail: bool,
    sleep_seconds: float,
    since: str | None = None,
    include_keywords: list[str] | None = None,
    exclude_keywords: list[str] | None = None,
    notice_only: bool = False,
    drop_undated: bool = False,
) -> tuple[list[NoticeItem], list[dict]]:
    notices: list[NoticeItem] = []
    errors: list[dict] = []
    section_name = section["name"]
    section_url = section["url"]

    try:
        first_html = fetch_text(section_url, session=session)
    except Exception as exc:  # noqa: BLE001
        return notices, [{"url": section_url, "error": str(exc)}]

    page_urls = _collect_section_page_urls(section_url, first_html, max_pages_per_org)
    html_by_url = {section_url: first_html}

    for page_url in page_urls:
        try:
            html = html_by_url.get(page_url) or fetch_text(page_url, session=session)
        except Exception as exc:  # noqa: BLE001
            errors.append({"url": page_url, "error": str(exc)})
            continue

        for item in parse_notice_list(html, page_url):
            title = item["title"]
            url = item["url"]
            publish_time = item.get("publish_time", "")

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
                    source_name=org.name,
                    source_url=section_url,
                    title=title,
                    url=url,
                    publish_time=publish_time,
                    content=content,
                    attachments=attachments,
                    tags=[org.name, section_name],
                    priority=_priority_for_org(org),
                )
            )

    return notices, errors


def fetch_scnu_org_announcements(
    org_keywords: list[str] | None = None,
    since: str | None = None,
    max_pages_per_org: int = 2,
    fetch_detail: bool = True,
    max_sections_per_org: int = 4,
    max_orgs: int = 0,
    include_keywords: list[str] | None = None,
    exclude_keywords: list[str] | None = None,
    notice_only: bool = False,
    drop_undated: bool = False,
    max_items: int = 0,
    directory_url: str = ORG_DIRECTORY_URL,
    session: Optional[requests.Session] = None,
    sleep_seconds: float = 0.5,
) -> dict:
    """Fetch notices from computer-related SCNU organization websites.

    The function first parses the official SCNU organization directory, filters
    computer-related colleges, discovers announcement-like sections on each
    home page, and finally emits normalized notice items.
    """
    session = session or create_session()
    errors: list[dict] = []
    notices: list[NoticeItem] = []
    org_keywords = org_keywords or DEFAULT_RELATED_KEYWORDS
    include_keywords = normalize_keywords(include_keywords)
    exclude_keywords = normalize_keywords(exclude_keywords)

    directory_html = fetch_text(directory_url, session=session)
    all_orgs = parse_organization_links(directory_html, directory_url=directory_url)
    related_orgs = filter_related_organizations(all_orgs, keywords=org_keywords)
    if max_orgs > 0:
        related_orgs = related_orgs[:max_orgs]

    org_summaries: list[dict] = []

    for org in related_orgs:
        try:
            home_html = fetch_text(org.url, session=session)
        except Exception as exc:  # noqa: BLE001
            errors.append({"url": org.url, "error": str(exc)})
            org_summaries.append({**org.to_dict(), "sections": []})
            continue

        discovered_sections = extract_section_links(
            home_html,
            org.url,
            limit=max_sections_per_org,
        )
        home_section = {"name": "学院首页", "url": org.url, "score": 70}
        if any(section["score"] >= 90 for section in discovered_sections):
            sections = discovered_sections + [home_section]
        else:
            sections = [home_section] + discovered_sections

        deduped_sections: list[dict] = []
        seen_section_urls: set[str] = set()
        for section in sections:
            key = section["url"].rstrip("/")
            if key in seen_section_urls:
                continue
            seen_section_urls.add(key)
            deduped_sections.append(section)
        sections = deduped_sections[:max_sections_per_org]

        org_summaries.append({**org.to_dict(), "sections": sections})

        for section in sections:
            section_notices, section_errors = _fetch_section_notices(
                org=org,
                section=section,
                session=session,
                max_pages_per_org=max_pages_per_org,
                fetch_detail=fetch_detail,
                sleep_seconds=sleep_seconds,
                since=since,
                include_keywords=include_keywords,
                exclude_keywords=exclude_keywords,
                notice_only=notice_only,
                drop_undated=drop_undated,
            )
            notices.extend(section_notices)
            errors.extend(section_errors)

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
        "source": "scnu_orgs",
        "source_name": "华南师范大学计算机相关机构网站",
        "source_url": directory_url,
        "count": len(notices),
        "fetched_at": _now_iso(),
        "filters": {
            "org_keywords": org_keywords,
            "since": since,
            "include_keywords": include_keywords,
            "exclude_keywords": exclude_keywords,
            "notice_only": notice_only,
            "drop_undated": drop_undated,
            "max_items": max_items,
        },
        "organizations": org_summaries,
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

    parser = argparse.ArgumentParser(description="抓取华师计算机相关学院公告")
    parser.add_argument("--keyword", action="append", dest="keywords", help="机构筛选关键词，可重复传入")
    parser.add_argument("--since", type=str, help="只保留该日期及之后的通知，格式 YYYY-MM-DD")
    parser.add_argument("--include-keyword", action="append", dest="include_keywords", help="只保留包含该关键词的条目，可重复传入")
    parser.add_argument("--exclude-keyword", action="append", dest="exclude_keywords", help="排除包含该关键词的条目，可重复传入")
    parser.add_argument("--notice-only", action="store_true", help="只保留标题更像通知/公告/报名/考试等事项的条目")
    parser.add_argument("--drop-undated", action="store_true", help="配合 --since 使用时丢弃无发布时间条目")
    parser.add_argument("--max-items", type=int, default=0, help="最多输出条数，0=不限制")
    parser.add_argument("--max-orgs", type=int, default=0, help="最多抓取机构数，0=不限制")
    parser.add_argument("--max-sections-per-org", type=int, default=4, help="每个机构最多抓取栏目数")
    parser.add_argument("--max-pages-per-org", type=int, default=2, help="每个栏目最多抓取列表页数")
    parser.add_argument("--directory-url", default=ORG_DIRECTORY_URL, help="学校机构目录页 URL")
    parser.add_argument("--no-detail", action="store_true", help="只抓列表，不抓详情正文")
    parser.add_argument("--output", "-o", type=str, help="输出 JSON 文件路径，默认 stdout")
    parser.add_argument("--compact", action="store_true", help="紧凑 JSON 输出")
    args = parser.parse_args()

    result = fetch_scnu_org_announcements(
        org_keywords=args.keywords,
        since=args.since,
        max_orgs=args.max_orgs,
        max_sections_per_org=args.max_sections_per_org,
        max_pages_per_org=args.max_pages_per_org,
        directory_url=args.directory_url,
        fetch_detail=not args.no_detail,
        include_keywords=args.include_keywords,
        exclude_keywords=args.exclude_keywords,
        notice_only=args.notice_only,
        drop_undated=args.drop_undated,
        max_items=args.max_items,
    )
    print(
        f"[INFO] 识别 {len(result['organizations'])} 个相关机构，抓取到 {result['count']} 条公告",
        file=sys.stderr,
    )

    json_text = json.dumps(result, ensure_ascii=False, indent=None if args.compact else 2)
    if args.output:
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(json_text)
        print(f"[INFO] 已写入 {args.output}", file=sys.stderr)
    else:
        print(json_text)


if __name__ == "__main__":
    main()
