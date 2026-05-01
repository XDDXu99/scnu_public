from scnu_public.parsers import extract_section_links, parse_notice_detail, parse_notice_list


def test_parse_notice_list():
    html = """
    <ul>
      <li><a href="/announce/1.html">关于开展测试活动的通知</a><span>2026-04-27</span></li>
      <li><a href="/about.html">首页</a></li>
    </ul>
    """
    items = parse_notice_list(html, "https://example.scnu.edu.cn/announce/")
    assert len(items) == 1
    assert items[0]["title"] == "关于开展测试活动的通知"
    assert items[0]["publish_time"] == "2026-04-27"
    assert items[0]["url"] == "https://example.scnu.edu.cn/announce/1.html"


def test_parse_notice_detail_attachment():
    html = """
    <html><head><title>测试通知</title></head>
    <body>
      <h1>测试通知</h1>
      <div class="article-info">发布时间：2026年4月27日</div>
      <div class="v_news_content"><p>请按时提交材料。</p><a href="files/a.docx">附件1.docx</a></div>
    </body></html>
    """
    detail = parse_notice_detail(html, "https://example.scnu.edu.cn/info/1.html")
    assert detail["title"] == "测试通知"
    assert detail["publish_time"] == "2026-04-27"
    assert "请按时提交材料" in detail["content"]
    assert detail["attachments"][0].url == "https://example.scnu.edu.cn/info/files/a.docx"


def test_extract_section_links():
    html = """
    <a href="/tzgg/">通知公告</a>
    <a href="/news/">学院新闻</a>
    """
    sections = extract_section_links(html, "https://cs.scnu.edu.cn/")
    assert sections[0]["name"] == "通知公告"
    assert sections[0]["url"] == "https://cs.scnu.edu.cn/tzgg/"
