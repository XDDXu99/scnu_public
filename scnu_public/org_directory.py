"""Parser for the SCNU organization directory page."""

from __future__ import annotations

from urllib.parse import urlparse

from bs4 import BeautifulSoup

from .models import Organization
from .parsers import make_absolute, normalize_space

ORG_DIRECTORY_URL = "https://www.scnu.edu.cn/a/20151026/29.html"

DEFAULT_RELATED_KEYWORDS = [
    "计算机",
    "数据科学",
    "人工智能",
    "软件",
    "信息技术",
    "工学",
    "电子",
]

KEYWORD_WEIGHTS = {
    "计算机": 1000,
    "数据科学": 92,
    "人工智能": 90,
    "软件": 85,
    "信息技术": 78,
    "工学": 65,
    "电子": 62,
}


def parse_organization_links(html: str, directory_url: str = ORG_DIRECTORY_URL) -> list[Organization]:
    """Parse organization websites from the SCNU directory page."""
    soup = BeautifulSoup(html, "lxml")
    orgs: list[Organization] = []
    seen: set[str] = set()

    for anchor in soup.find_all("a", href=True):
        name = normalize_space(anchor.get_text(" ", strip=True))
        href = anchor.get("href", "").strip()
        if not name or not href:
            continue

        url = make_absolute(directory_url, href)
        host = urlparse(url).netloc
        if not host.endswith("scnu.edu.cn"):
            continue

        if not any(token in name for token in ("学院", "学部", "研究院", "中心", "教学部")):
            continue

        key = f"{name}|{url}"
        if key in seen:
            continue
        seen.add(key)
        orgs.append(Organization(name=name, url=url))

    return orgs


def score_organization(org: Organization, keywords: list[str] | None = None) -> Organization:
    """Score an organization by computer-related keywords."""
    keywords = keywords or DEFAULT_RELATED_KEYWORDS
    matched: list[str] = []
    score = 0
    searchable = f"{org.name} {org.url}"

    for keyword in keywords:
        if keyword in searchable:
            matched.append(keyword)
            score += KEYWORD_WEIGHTS.get(keyword, 50)

    return Organization(
        name=org.name,
        url=org.url,
        score=score,
        matched_keywords=matched,
    )


def filter_related_organizations(
    orgs: list[Organization],
    keywords: list[str] | None = None,
) -> list[Organization]:
    """Filter and sort computer-related organizations."""
    scored = [score_organization(org, keywords=keywords) for org in orgs]
    related = [org for org in scored if org.score > 0]
    related.sort(key=lambda item: (item.score, item.name), reverse=True)
    return related
