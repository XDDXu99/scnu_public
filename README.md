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

只保留标题或正文中包含指定关键词的通知：

```bash
python fetch_youth.py --max-pages 3 --include-keyword 三下乡 --include-keyword 竞赛 -o youth_filtered.json
```

只输出更像“可执行通知事项”的标题，并限制最多 20 条：

```bash
python fetch_youth.py --max-pages 5 --notice-only --max-items 20 -o youth_tasks.json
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

只抓取计算机学院中标题或正文包含“转专业”“考试”等关键词的通知类条目：

```bash
python fetch_orgs.py --keyword 计算机 --max-orgs 1 --notice-only --include-keyword 转专业 --include-keyword 考试 -o cs_tasks.json
```

只保留某天之后发布的条目，并丢弃无法识别发布时间的条目：

```bash
python fetch_orgs.py --max-orgs 3 --since 2026-01-01 --drop-undated -o org_recent.json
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
    include_keywords=["三下乡", "竞赛"],
    notice_only=True,
    max_items=20,
)

print(data["count"])
print(data["items"][0]["title"])
```

### 计算机相关机构通知

```python
from scnu_public import fetch_scnu_org_announcements

data = fetch_scnu_org_announcements(
    org_keywords=["计算机", "数据科学", "人工智能"],
    since="2026-01-01",
    max_orgs=3,
    max_sections_per_org=3,
    max_pages_per_org=1,
    fetch_detail=True,
    include_keywords=["转专业", "考试"],
    notice_only=True,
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
  "filters": {
    "since": "2026-05-01",
    "include_keywords": ["三下乡"],
    "exclude_keywords": [],
    "notice_only": true,
    "drop_undated": false,
    "max_items": 20
  },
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
- `filters`：本次抓取使用的过滤条件，便于下游追踪数据来源。
- `errors`：单页抓取失败时记录错误，不中断整体抓取。

输出条目会在去重和过滤后按 `publish_time` 降序排列；无法识别发布时间的条目会排在最后。

## 爬取能力边界

本模块定位为“公开网页通知抓取器”，不是通用浏览器自动化系统，也不是最终日程生成系统。下面列出当前能完成和不能完成的范围，便于后续同学或 AI 接手时判断是否需要扩展。

### 能完成的爬取

- 能抓取华师共青团“通知公告”列表页及分页，默认入口为 `https://youth.scnu.edu.cn/announce/`。
- 能抓取校团委通知详情页正文，并识别详情页中的常见附件链接，如 `.doc`、`.docx`、`.xls`、`.xlsx`、`.ppt`、`.pptx`、`.pdf`、`.zip`、`.rar`。
- 能从华南师范大学学校机构目录页解析学院、学部、研究院、中心等公开机构入口。
- 能按机构关键词筛选计算机相关机构，默认优先级为计算机学院最高，其次覆盖数据科学、人工智能、软件、信息技术、工学、电子等相关关键词。
- 能对学院首页和发现到的“通知公告 / 公告通知 / 学院通知 / 教务通知 / 学生工作 / 本科生教育 / 研究生教育”等栏目进行列表解析。
- 能解析传统静态 HTML 列表中的标题、详情链接、发布时间，并将相对链接转为绝对链接。
- 能从详情页或 URL 中提取发布时间，支持 `2026-04-27`、`2026年4月27日`、`4月27日`、`/a/20260427/123.html` 等常见格式。
- 能输出统一 JSON，包含 `id`、`source_name`、`source_url`、`title`、`url`、`publish_time`、`content`、`attachments`、`tags`、`priority` 等字段。
- 能通过 `--since`、`--include-keyword`、`--exclude-keyword`、`--notice-only`、`--drop-undated`、`--max-items` 控制输出范围。
- 能在单个页面失败时把错误写入 `errors` 字段，尽量不中断其他页面抓取。

### 不能完成的爬取

- 不能抓取需要统一身份认证、账号密码、验证码、短信验证或校园 VPN 权限的页面；这类页面应继续使用登录态浏览器方案。
- 不能绕过网站反爬、访问控制、robots 限制或微信平台限制；微信公众号批量自动抓取不属于本模块范围。
- 不能保证抓取所有学院所有栏目。学院网站结构差异较大，当前采用“通用解析 + 关键词栏目发现”，个别特殊站点需要额外适配。
- 不能保证所有正文都完全去除导航、页脚、版权信息。解析器已做常见清洗，但不同 CMS 模板可能仍需人工补规则。
- 不能下载附件文件本体，只提取附件名称和 URL。如果下游需要读取附件内容，需要另写下载与文档解析模块。
- 不能直接生成最终待办、日历事件、飞书记录或 Notion 页面。本模块只输出原文和基础字段，截止时间、办理地点、适用对象、所需材料等复杂字段应交给 AI 结构化层处理。
- 不能稳定解析由 JavaScript 运行后才生成的列表内容。当前首选 `requests + BeautifulSoup`，未内置 Playwright 渲染兜底。
- 不能对自然语言中的所有相对日期做高精度归一化，例如“下周三”“报名结束前三天”“另行通知”等表达需要下游语义解析。
- 不能替代人工核验。学校通知具有实际事务影响，下游在写入日历或提醒前应保留原文链接和人工校正入口。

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
- 通知类标题和关键词过滤。
- 通用列表页解析。
- 详情页标题、正文、附件解析。
- 学院首页栏目发现。

## 注意事项

1. 公开网页结构可能变化。如果某个学院网站改版，需要在 `parsers.py` 或 `college.py` 中补充站点适配规则。
2. 计算机学院首页会混合展示新闻、通知、党建、本科教育等栏目，当前模块会优先保证召回率，下游可再按标题关键词或 AI 结构化结果过滤。
3. `fetch_detail=True` 会逐条访问详情页，速度较慢，但能获得正文和附件。只想快速检查列表时使用 `--no-detail`。
4. 本模块没有登录逻辑。需要统一身份认证的校内平台应继续使用 `demo` 中的 Playwright 登录态方案。
5. 请控制 `max_pages`、`max_orgs`、`max_sections_per_org` 等参数，避免对学校网站造成不必要压力。
