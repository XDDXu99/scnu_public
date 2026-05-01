# 华南师范大学公开通知抓取器

本仓库是“智踪校事”项目中的公开网页抓取模块，负责抓取不需要统一身份认证的华南师范大学公开网站通知信息，并以统一 JSON 结构向下游流出数据。

当前覆盖两个数据源：

- 华师共青团通知公告：`https://youth.scnu.edu.cn/announce/`
- 学校机构目录中的计算机相关机构网站：从 `https://www.scnu.edu.cn/a/20151026/29.html` 解析机构入口，优先抓取计算机学院，其次可扩展到数据科学与工程学院、人工智能学院等相关站点。

本模块只负责“抓取、解析、清洗、去重、输出 JSON”。AI 结构化抽取、飞书日历、飞书多维表格、Notion 数据库等同步逻辑应放在下游模块中处理。

## 项目结构

```text
scnu_public/
├── fetch_youth.py                 # 校团委通知抓取 CLI/import 包装
├── fetch_orgs.py                  # 学校机构/学院公告抓取 CLI/import 包装
├── pyproject.toml                 # 可编辑安装配置
├── requirements.txt               # pip 依赖列表
├── README.md
├── scnu_public/
│   ├── __init__.py
│   ├── college.py                 # 机构目录 + 学院站点抓取
│   ├── date_extract.py            # 日期解析
│   ├── http.py                    # HTTP session、请求重试、编码处理
│   ├── models.py                  # NoticeItem、Attachment、Organization
│   ├── org_directory.py           # 学校机构目录页解析与相关机构筛选
│   ├── parsers.py                 # 列表页、详情页、附件、栏目解析
│   ├── state.py                   # 指纹和去重工具
│   └── youth.py                   # 华师共青团通知抓取
└── tests/
    ├── test_date_extract.py
    └── test_parsers.py
```

## Conda 环境

建议使用 Python 3.11。Python 3.10 及以上均可，当前开发自检环境为 Python 3.12。

```bash
conda create -n scnu-public python=3.11 -y
conda activate scnu-public
```

进入本目录后安装依赖：

```bash
cd scnu_public
pip install -r requirements.txt
```

推荐开发模式安装，这样可以直接使用命令行入口 `fetch-scnu-youth` 和 `fetch-scnu-orgs`：

```bash
pip install -e .[dev]
```

依赖说明：

- `requests`：抓取公开网页 HTML。
- `beautifulsoup4`：解析 HTML。
- `lxml`：作为 BeautifulSoup 的高性能解析器。
- `pytest`：运行离线单元测试。

## 使用方法

### 1. 抓取华师共青团通知公告

只抓取列表，不抓详情正文：

```bash
python fetch_youth.py --max-pages 1 --no-detail
```

抓取列表和详情正文，并保存为 JSON：

```bash
python fetch_youth.py --max-pages 3 -o youth_notices.json
```

只保留某天之后的通知：

```bash
python fetch_youth.py --max-pages 3 --since 2026-05-01 -o youth_recent.json
```

如果已经执行过 `pip install -e .[dev]`，也可以使用命令行入口：

```bash
fetch-scnu-youth --max-pages 3 -o youth_notices.json
```

### 2. 抓取计算机相关机构公告

只抓取机构和列表，不抓详情正文：

```bash
python fetch_orgs.py --max-orgs 1 --max-sections-per-org 1 --max-pages-per-org 1 --no-detail
```

抓取计算机相关机构的列表和详情正文：

```bash
python fetch_orgs.py --max-orgs 3 --max-sections-per-org 3 --max-pages-per-org 1 -o org_notices.json
```

自定义机构关键词：

```bash
python fetch_orgs.py --keyword 计算机 --keyword 人工智能 --max-orgs 2 -o org_ai_cs.json
```

使用安装后的命令行入口：

```bash
fetch-scnu-orgs --max-orgs 3 --max-sections-per-org 3 -o org_notices.json
```

## Python 调用接口

### 校团委通知

```python
from scnu_public import fetch_youth_announcements

data = fetch_youth_announcements(
    max_pages=3,
    since="2026-05-01",
    fetch_detail=True,
)

print(data["count"])
print(data["items"][0]["title"])
```

### 计算机相关机构通知

```python
from scnu_public import fetch_scnu_org_announcements

data = fetch_scnu_org_announcements(
    org_keywords=["计算机", "数据科学", "人工智能"],
    max_orgs=3,
    max_sections_per_org=3,
    max_pages_per_org=1,
    fetch_detail=True,
)

for item in data["items"]:
    print(item["source_name"], item["publish_time"], item["title"])
```

## 输出格式

两个抓取入口都会返回 JSON 可序列化的 `dict`，核心结构一致：

```json
{
  "source": "scnu_youth",
  "source_name": "共青团华南师范大学委员会",
  "source_url": "https://youth.scnu.edu.cn/announce/",
  "count": 1,
  "fetched_at": "2026-05-01T14:30:00+08:00",
  "items": [
    {
      "id": "sha1指纹",
      "source_name": "共青团华南师范大学委员会",
      "source_url": "https://youth.scnu.edu.cn/announce/",
      "title": "关于开展……的通知",
      "url": "https://youth.scnu.edu.cn/announce/2026/0501/19034.html",
      "publish_time": "2026-05-01",
      "content": "正文纯文本",
      "attachments": [
        {
          "name": "附件1.docx",
          "url": "https://..."
        }
      ],
      "tags": ["团委", "通知公告"],
      "priority": 80
    }
  ],
  "errors": []
}
```

字段说明：

- `id`：稳定指纹，基于标题、发布时间和原文 URL 生成。
- `source_name`：来源站点或学院名称。
- `source_url`：列表页、栏目页或首页 URL。
- `title`：通知标题。
- `url`：原文详情页 URL。
- `publish_time`：发布时间，尽量标准化为 `YYYY-MM-DD`。
- `content`：详情页正文。使用 `--no-detail` 时为空。
- `attachments`：详情页中的附件链接。
- `tags`：来源和栏目标签。
- `priority`：优先级。计算机学院和校团委通知会给较高优先级。
- `errors`：单页抓取失败时记录错误，不中断整体抓取。

## 测试

运行离线单元测试：

```bash
cd scnu_public
pytest -q
```

或者不安装包时从项目根目录运行：

```powershell
$env:PYTHONPATH="E:\code work\grap\scnu_public"
python -m pytest .\scnu_public\tests -q
```

当前测试覆盖：

- 中文日期解析。
- URL 中日期解析。
- 通用列表页解析。
- 详情页标题、正文、附件解析。
- 学院首页栏目发现。

## 注意事项

1. 公开网页结构可能变化。如果某个学院网站改版，需要在 `parsers.py` 或 `college.py` 中补充站点适配规则。
2. 计算机学院首页会混合展示新闻、通知、党建、本科教育等栏目，当前模块会优先保证召回率，下游可再按标题关键词或 AI 结构化结果过滤。
3. `fetch_detail=True` 会逐条访问详情页，速度较慢，但能获得正文和附件。只想快速检查列表时使用 `--no-detail`。
4. 本模块没有登录逻辑。需要统一身份认证的校内平台应继续使用 `demo` 中的 Playwright 登录态方案。
5. 请控制 `max_pages`、`max_orgs`、`max_sections_per_org` 等参数，避免对学校网站造成不必要压力。
