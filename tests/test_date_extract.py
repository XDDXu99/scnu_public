from scnu_public.date_extract import parse_date_from_url, parse_publish_date


def test_parse_publish_date_dash():
    assert parse_publish_date("发布时间：2026-04-27") == "2026-04-27"


def test_parse_publish_date_chinese():
    assert parse_publish_date("发布日期：2026年4月7日") == "2026-04-07"


def test_parse_publish_date_month_day():
    assert parse_publish_date("4月9日", default_year=2026) == "2026-04-09"


def test_parse_date_from_url():
    assert parse_date_from_url("https://example.scnu.edu.cn/a/20260407/5949.html") == "2026-04-07"
