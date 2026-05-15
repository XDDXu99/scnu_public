"""Filtering helpers for normalized notice items."""

from __future__ import annotations

from collections.abc import Iterable

from .models import NoticeItem

NOTICE_TITLE_KEYWORDS = (
    "通知",
    "公告",
    "公示",
    "报名",
    "申报",
    "评选",
    "选拔",
    "考试",
    "答辩",
    "讲座",
    "竞赛",
    "比赛",
    "招聘",
    "安排",
    "截止",
    "提交",
    "缴费",
    "立项",
    "培训",
    "征集",
    "遴选",
    "资助",
    "奖学金",
)


def normalize_keywords(keywords: Iterable[str] | None) -> list[str]:
    """Normalize CLI/import keyword values."""
    if not keywords:
        return []
    return [keyword.strip() for keyword in keywords if keyword and keyword.strip()]


def contains_any(text: str, keywords: Iterable[str] | None) -> bool:
    """Return whether text contains any keyword."""
    normalized = normalize_keywords(keywords)
    if not normalized:
        return False
    return any(keyword in (text or "") for keyword in normalized)


def is_notice_like_title(title: str) -> bool:
    """Return whether a title looks like an actionable notice/announcement."""
    return contains_any(title, NOTICE_TITLE_KEYWORDS)


def keep_by_basic_filters(
    title: str,
    publish_time: str = "",
    since: str | None = None,
    include_keywords: Iterable[str] | None = None,
    exclude_keywords: Iterable[str] | None = None,
    notice_only: bool = False,
    drop_undated: bool = False,
) -> bool:
    """Apply filters that only need title and publish_time."""
    if since:
        if not publish_time:
            if drop_undated:
                return False
        elif publish_time < since:
            return False

    if include_keywords and not contains_any(title, include_keywords):
        return False

    if exclude_keywords and contains_any(title, exclude_keywords):
        return False

    if notice_only and not is_notice_like_title(title):
        return False

    return True


def filter_notice_items(
    items: list[NoticeItem],
    since: str | None = None,
    include_keywords: Iterable[str] | None = None,
    exclude_keywords: Iterable[str] | None = None,
    notice_only: bool = False,
    drop_undated: bool = False,
    max_items: int = 0,
) -> list[NoticeItem]:
    """Filter normalized notice items and optionally cap the result count."""
    output: list[NoticeItem] = []
    sorted_items = sorted(
        items,
        key=lambda item: (item.publish_time or "0000-00-00", item.title),
        reverse=True,
    )

    for item in sorted_items:
        searchable = " ".join([item.title, item.content, " ".join(item.tags)])
        if not keep_by_basic_filters(
            item.title,
            publish_time=item.publish_time,
            since=since,
            include_keywords=None,
            exclude_keywords=None,
            notice_only=notice_only,
            drop_undated=drop_undated,
        ):
            continue

        if include_keywords and not contains_any(searchable, include_keywords):
            continue
        if exclude_keywords and contains_any(searchable, exclude_keywords):
            continue

        output.append(item)
        if max_items > 0 and len(output) >= max_items:
            break

    return output
