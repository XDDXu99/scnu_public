"""Reusable HTML parsers for announcement-like pages."""

from __future__ import annotations

import re
from collections.abc import Iterable
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup, Tag

from .date_extract import parse_date_from_url, parse_publish_date
from .models import Attachment

ATTACHMENT_EXTENSIONS = (
    ".doc",
    ".docx",
    ".xls",
    ".xlsx",
    ".ppt",
    ".pptx",
    ".pdf",
    ".zip",
    ".rar",
    ".7z",
)

NAV_TEXTS = {
    "主页",
    "首页",
    "更多",
    "更多>>",
    "查看详情",
    "详情",
    "通知公告",
    "公告通知",
    "学院新闻",
    "新闻动态",
    "招聘公告",
    "学院概况",
    "组织机构",
    "人才培养",
    "科学研究",
    "学生工作",
    "本科生教育",
    "研究生教育",
    "上一页",
    "下一页",
    "尾页",
    "末页",
    "返回",
    "网站地图",
    "english",
}

SECTION_KEYWORDS = [
    ("通知公告", 100),
    ("公告通知", 100),
    ("学院通知", 95),
    ("教务通知", 92),
    ("科研通知", 85),
    ("学生工作", 80),
    ("本科生教育", 76),
    ("研究生教育", 76),
    ("人才培养", 65),
    ("新闻公告", 60),
    ("通知", 55),
    ("公告", 55),
]


def normalize_space(text: str) -> str:
    """Collapse whitespace in text."""
    return " ".join((text or "").split())


def make_absolute(base_url: str, href: str) -> str:
    """Resolve href against base_url."""
    return urljoin(base_url, (href or "").strip())


def same_site_or_relative(base_url: str, href: str) -> bool:
    """Return whether href is relative or points to the same host."""
    if not href:
        return False
    href = href.strip()
    if href.startswith(("#", "javascript:", "mailto:", "tel:")):
        return False
    parsed = urlparse(href)
    if not parsed.netloc:
        return True
    return parsed.netloc == urlparse(base_url).netloc


def is_attachment_url(url: str) -> bool:
    """Return whether a URL looks like a downloadable attachment."""
    lower = url.lower().split("?", 1)[0]
    return any(lower.endswith(ext) for ext in ATTACHMENT_EXTENSIONS)


def _looks_like_section_url(url: str) -> bool:
    """Return whether a URL looks like a column/section rather than a detail page."""
    parsed = urlparse(url)
    path = parsed.path.lower().rstrip("/")
    if not path:
        return True
    if path.endswith((".html", ".htm", ".shtml")):
        return False
    return True


def _node_context_text(anchor: Tag, max_depth: int = 5) -> str:
    node: Tag | None = anchor
    best = normalize_space(anchor.get_text(" ", strip=True))

    for _ in range(max_depth):
        if node is None or node.parent is None or not isinstance(node.parent, Tag):
            break
        node = node.parent
        text = normalize_space(node.get_text(" ", strip=True))
        if len(text) > len(best) and len(text) <= 900:
            best = text
        if len(text) <= 900 and parse_publish_date(text):
            return text

    return best


def _looks_like_notice_title(text: str) -> bool:
    if not text:
        return False
    stripped = normalize_space(text)
    if len(stripped) < 4 or len(stripped) > 140:
        return False
    if stripped.lower() in NAV_TEXTS or stripped in NAV_TEXTS:
        return False
    if re.fullmatch(r"\d+", stripped):
        return False
    return True


def parse_notice_list(html: str, page_url: str) -> list[dict]:
    """Parse a generic announcement list page.

    Returns dictionaries with title, url and publish_time.
    The parser intentionally favors recall: downstream de-duplication and detail
    extraction will remove repeated links and non-notice noise.
    """
    soup = BeautifulSoup(html, "lxml")
    items: list[dict] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        title = normalize_space(anchor.get_text(" ", strip=True))
        href = anchor.get("href", "").strip()

        if not _looks_like_notice_title(title):
            continue
        if not same_site_or_relative(page_url, href):
            continue

        url = make_absolute(page_url, href)
        if is_attachment_url(url):
            continue
        if _looks_like_section_url(url):
            continue

        context = _node_context_text(anchor)
        url_publish_time = parse_date_from_url(url)
        publish_time = url_publish_time or parse_publish_date(context)

        keyword_hit = any(
            keyword in title
            for keyword in (
                "通知",
                "公告",
                "公示",
                "报名",
                "申报",
                "竞赛",
                "比赛",
                "讲座",
                "会议",
                "选拔",
                "招聘",
                "安排",
            )
        )
        href_hit = any(token in url.lower() for token in ("/announce/", "/info/", "/article/", "/tz"))
        if not (publish_time or keyword_hit or href_hit):
            continue
        if not publish_time and not keyword_hit:
            continue
        if not publish_time and len(title) < 8:
            continue

        key = f"{title}|{url}"
        if key in seen:
            continue
        seen.add(key)
        items.append({"title": title, "url": url, "publish_time": publish_time})

    return items


def extract_attachments(soup: BeautifulSoup, detail_url: str) -> list[Attachment]:
    """Extract downloadable attachments from a detail page."""
    attachments: list[Attachment] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        href = anchor.get("href", "").strip()
        if not href or href.startswith(("javascript:", "#", "mailto:", "tel:")):
            continue

        url = make_absolute(detail_url, href)
        text = normalize_space(anchor.get_text(" ", strip=True))
        if not text:
            text = url.rsplit("/", 1)[-1]

        if not is_attachment_url(url) and not any(ext in text.lower() for ext in ATTACHMENT_EXTENSIONS):
            continue

        if url in seen:
            continue
        seen.add(url)
        attachments.append(Attachment(name=text, url=url))

    return attachments


def _candidate_content_nodes(soup: BeautifulSoup) -> Iterable[Tag]:
    selectors = [
        "article",
        ".article",
        ".article-content",
        ".article_content",
        ".content",
        ".content-main",
        ".main-content",
        ".news-content",
        ".news_content",
        ".detail",
        ".detail-content",
        ".v_news_content",
        ".wp_articlecontent",
        "#vsb_content",
        "#vsb_content_2",
        "#content",
    ]
    yielded: set[int] = set()
    for selector in selectors:
        for node in soup.select(selector):
            if isinstance(node, Tag) and id(node) not in yielded:
                yielded.add(id(node))
                yield node
    body = soup.body
    if body is not None and id(body) not in yielded:
        yield body


def extract_title(soup: BeautifulSoup, fallback_title: str = "") -> str:
    """Extract the best title from a detail page."""
    for selector in ("h1", ".title", ".article-title", ".news-title", ".detail-title"):
        node = soup.select_one(selector)
        if node:
            text = normalize_space(node.get_text(" ", strip=True))
            if _looks_like_notice_title(text):
                return text

    if soup.title:
        title = normalize_space(soup.title.get_text(" ", strip=True))
        title = re.split(r"[-_—|]-?| - | _ | \| ", title)[0].strip()
        if _looks_like_notice_title(title):
            return title

    return fallback_title


def extract_publish_time(soup: BeautifulSoup, fallback: str = "") -> str:
    """Extract publish time from common metadata areas."""
    meta_selectors = [
        ".time",
        ".date",
        ".article-info",
        ".news-info",
        ".info",
        ".source",
        ".pubdate",
        ".publish",
    ]
    for selector in meta_selectors:
        for node in soup.select(selector):
            value = parse_publish_date(node.get_text(" ", strip=True))
            if value:
                return value

    text = normalize_space(soup.get_text(" ", strip=True))
    for marker in ("发布时间", "发布日期", "发表时间", "更新时间", "时间"):
        index = text.find(marker)
        if index >= 0:
            value = parse_publish_date(text[index : index + 80])
            if value:
                return value

    return fallback


def extract_content(soup: BeautifulSoup) -> str:
    """Extract main text content from a detail page."""
    for script in soup(["script", "style", "noscript"]):
        script.decompose()

    best_text = ""
    best_score = -1
    for node in _candidate_content_nodes(soup):
        text = normalize_space(node.get_text("\n", strip=True))
        if not text:
            continue
        nav_penalty = sum(text.count(token) for token in ("首页", "上一页", "下一页", "版权所有", "联系方式"))
        score = len(text) - nav_penalty * 100
        if score > best_score:
            best_score = score
            best_text = text

    return best_text


def clean_detail_content(content: str, title: str = "") -> str:
    """Trim common navigation and footer noise around detail content."""
    text = normalize_space(content)
    if title:
        pos = text.find(title)
        if 0 <= pos < 1500:
            text = text[pos:]

    for marker in ("相关链接", "联系方式", "华南师范大学 版权所有", "版权所有", "Copyright ©"):
        pos = text.find(marker)
        if pos >= 300:
            text = text[:pos]

    return normalize_space(text)


def parse_notice_detail(
    html: str,
    detail_url: str,
    fallback_title: str = "",
    fallback_publish_time: str = "",
) -> dict:
    """Parse a notice detail page into title, publish_time, content, attachments."""
    soup = BeautifulSoup(html, "lxml")
    title = extract_title(soup, fallback_title=fallback_title)
    if fallback_title and (
        title in NAV_TEXTS
        or len(title) < 8
        or (len(fallback_title) > len(title) + 8 and title not in fallback_title)
    ):
        title = fallback_title
    publish_time = extract_publish_time(soup, fallback=fallback_publish_time)
    content = clean_detail_content(extract_content(soup), title=title)
    attachments = extract_attachments(soup, detail_url)

    return {
        "title": title,
        "publish_time": publish_time,
        "content": content,
        "attachments": attachments,
    }


def extract_section_links(home_html: str, home_url: str, limit: int = 6) -> list[dict]:
    """Discover likely announcement section links from a college home page."""
    soup = BeautifulSoup(home_html, "lxml")
    candidates: list[dict] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        text = normalize_space(anchor.get_text(" ", strip=True))
        href = anchor.get("href", "").strip()
        if not text or not same_site_or_relative(home_url, href):
            continue

        score = 0
        for keyword, weight in SECTION_KEYWORDS:
            if keyword in text:
                score = max(score, weight)

        if score <= 0:
            continue

        url = make_absolute(home_url, href)
        if not _looks_like_section_url(url) and len(text) > 8:
            continue
        key = f"{text}|{url}"
        if key in seen:
            continue
        seen.add(key)
        candidates.append({"name": text, "url": url, "score": score})

    candidates.sort(key=lambda item: item["score"], reverse=True)
    return candidates[:limit]


def extract_pagination_urls(html: str, current_url: str, max_pages: int) -> list[str]:
    """Extract pagination URLs from a list page."""
    if max_pages <= 1:
        return [current_url]

    soup = BeautifulSoup(html, "lxml")
    urls = [current_url]
    seen = {current_url}

    for anchor in soup.find_all("a", href=True):
        text = normalize_space(anchor.get_text(" ", strip=True))
        if not re.fullmatch(r"\d+", text):
            continue
        page_no = int(text)
        if page_no < 2 or page_no > max_pages:
            continue
        href = anchor.get("href", "").strip()
        if not same_site_or_relative(current_url, href):
            continue
        url = make_absolute(current_url, href)
        if url in seen:
            continue
        seen.add(url)
        urls.append(url)

    return urls[:max_pages]
