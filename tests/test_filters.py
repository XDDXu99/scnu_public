from scnu_public.filters import filter_notice_items, is_notice_like_title
from scnu_public.models import NoticeItem


def test_is_notice_like_title():
    assert is_notice_like_title("关于开展测试报名工作的通知")
    assert not is_notice_like_title("学院举行学术交流活动")


def test_filter_notice_items_by_since_and_keyword():
    items = [
        NoticeItem(
            id="1",
            source_name="计算机学院",
            source_url="https://example.scnu.edu.cn/",
            title="关于开展转专业报名的通知",
            url="https://example.scnu.edu.cn/a/1.html",
            publish_time="2026-04-01",
            content="提交材料",
        ),
        NoticeItem(
            id="2",
            source_name="计算机学院",
            source_url="https://example.scnu.edu.cn/",
            title="学院举行学术交流活动",
            url="https://example.scnu.edu.cn/a/2.html",
            publish_time="2026-03-01",
            content="新闻",
        ),
    ]

    result = filter_notice_items(
        items,
        since="2026-04-01",
        include_keywords=["材料"],
        notice_only=True,
    )

    assert [item.id for item in result] == ["1"]
