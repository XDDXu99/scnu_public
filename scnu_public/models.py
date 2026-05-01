"""Data models for public SCNU announcement crawlers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Attachment:
    """A file linked from an announcement detail page."""

    name: str
    url: str

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class NoticeItem:
    """Normalized announcement item emitted to downstream tasks."""

    id: str
    source_name: str
    source_url: str
    title: str
    url: str
    publish_time: str = ""
    content: str = ""
    attachments: list[Attachment] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    priority: int = 50

    def to_dict(self) -> dict:
        data = asdict(self)
        data["attachments"] = [item.to_dict() for item in self.attachments]
        return data


@dataclass
class Organization:
    """Organization website discovered from the SCNU directory page."""

    name: str
    url: str
    score: int = 0
    matched_keywords: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)
