# 拼多多列表页半自动采集实现计划

> **给执行代理：** 执行本计划时，必须使用 `subagent-driven-development` 或 `executing-plans` 技能。所有任务使用 checkbox 逐步推进，完成一个任务就验证并提交一次。

**目标：** 实现一个拼多多列表页半自动采集工具：用户在 MuMu 模拟器里手动搜索和滚动，脚本按屏保存截图、UI XML、文本节点、商品候选记录，并更新品牌级 raw CSV。

**架构：** 将 ADB 操作、XML 解析、session 落盘、交互式 CLI 拆成独立模块，放在 `scripts/pinduoduo/` 下。纯解析和落盘逻辑用 pytest 自动测试；真实 ADB 采集用 MuMu 做一次人工验证。

**技术栈：** Python 3、标准库 `subprocess` / `argparse` / `xml.etree.ElementTree`、pandas、pytest、MuMu ADB、Android `uiautomator`。

---

## 范围确认

本计划只实现已批准 spec 中的第一版 MVP：

- 只采集拼多多 App 搜索结果列表页。
- 用户手动登录、搜索、滚动。
- 脚本只在用户按 Enter 时采当前屏。
- 数据来源以 `uiautomator dump` 导出的 UI XML 为主，截图作为证据。
- OCR、Charles 抓包、商品详情页、评论页都不进入第一版主流程。

## 文件结构

新增文件：

- `scripts/pinduoduo/__init__.py`：拼多多脚本包标记。
- `scripts/pinduoduo/_xml_parser.py`：解析 UI XML，提取文本节点和商品候选。
- `scripts/pinduoduo/_listing_session.py`：创建 session 目录、写 metadata、写每屏 CSV、写 session CSV、更新品牌级 raw CSV。
- `scripts/pinduoduo/_adb.py`：封装 ADB 路径查找、设备检查、截图、XML dump 和 pull。
- `scripts/pinduoduo/01_capture_listings_manual.py`：人工滚动、按屏采集的 CLI 入口。
- `tests/pinduoduo/__init__.py`：测试包标记。
- `tests/pinduoduo/test_xml_parser.py`：XML 解析测试。
- `tests/pinduoduo/test_listing_session.py`：session 落盘测试。
- `tests/pinduoduo/test_adb.py`：ADB wrapper 测试。
- `tests/pinduoduo/test_capture_cli.py`：CLI 编排测试。
- `docs/pipeline_flow/pinduoduo_pipeline.md`：拼多多流程说明。

修改文件：

- `README.md`：增加拼多多半自动采集运行方式。

## 任务 1：实现 XML 解析核心

**涉及文件：**

- 新建：`scripts/pinduoduo/__init__.py`
- 新建：`scripts/pinduoduo/_xml_parser.py`
- 新建：`tests/pinduoduo/__init__.py`
- 新建：`tests/pinduoduo/test_xml_parser.py`

### 步骤

- [ ] **1. 写失败测试**

在 `tests/pinduoduo/test_xml_parser.py` 中构造一段小型拼多多 UI XML fixture，覆盖以下行为：

- `parse_bounds("[14,820][523,849]")` 返回 `(14, 820, 523, 849)`。
- `extract_text_nodes(xml_text)` 能提取非空文本、`class`、`resource-id`、原始 `bounds` 和坐标。
- `extract_listing_cards(...)` 能从两个 `tv_title` 节点中解析出两个商品候选。
- 能过滤顶部排序栏和筛选标签，例如 `综合`、`五星好店`。
- 第一条候选能解析：
  - `raw_title = "【新鲜山东净大葱】山东新鲜大葱"`
  - `raw_price_text = "¥ 7"`
  - `raw_heat_text = "10万+人下单后3天内收到货 | 全店总售394万+件"`
  - `raw_service_text = "先用后付 | 限购1件"`
- 第二条候选能解析：
  - `raw_title = "【叶葱】山东铁杆精品大葱章丘新鲜蔬菜"`
  - `raw_price_text = "券后 ¥ 5.9"`
  - `raw_heat_text = "1.5万人下单后2天内收到货 | 全店总售128万+件"`
  - `raw_service_text = "坏了包赔"`

- [ ] **2. 运行测试，确认失败**

```powershell
pytest tests/pinduoduo/test_xml_parser.py -v
```

预期：因为 `scripts.pinduoduo._xml_parser` 尚不存在，测试失败。

- [ ] **3. 实现 `_xml_parser.py`**

实现以下接口：

```python
PARSER_VERSION = "pdd_listing_xml_v1"
TITLE_RESOURCE_ID = "com.xunmeng.pinduoduo:id/tv_title"

@dataclass(frozen=True)
class TextNode:
    text: str
    class_name: str
    resource_id: str
    bounds: str
    left: int
    top: int
    right: int
    bottom: int

def clean_text(value: object) -> str: ...
def parse_bounds(bounds: str) -> tuple[int, int, int, int]: ...
def extract_text_nodes(xml_text: str) -> list[TextNode]: ...
def text_nodes_to_records(nodes: list[TextNode]) -> list[dict[str, object]]: ...
def extract_listing_cards(...) -> list[dict[str, object]]: ...
```

实现要点：

- 用 `xml.etree.ElementTree` 解析 XML。
- 只保留 `text` 非空的节点。
- 商品标题优先识别 `resource-id == com.xunmeng.pinduoduo:id/tv_title`。
- 过滤顶部区域，建议 `bottom <= 300` 的标题节点不作为商品。
- 以标题节点为锚点，将同列、标题下方约 140 像素内的文本归入同一卡片。
- 价格文本识别 `¥` 及其相邻数字，保留 `券后`、`限1件` 等前缀。
- 热度文本识别 `人下单`、`已拼`、`已抢`、`全店总售`。
- 服务文本识别 `先用后付`、`坏了包赔`、`限购`、`限1件`、`立减`。
- 输出字段必须匹配 spec 中的 raw CSV 字段。

- [ ] **4. 再次运行测试，确认通过**

```powershell
pytest tests/pinduoduo/test_xml_parser.py -v
```

预期：3 个 XML parser 测试全部通过。

- [ ] **5. 提交**

```powershell
git add scripts/pinduoduo/__init__.py scripts/pinduoduo/_xml_parser.py tests/pinduoduo/__init__.py tests/pinduoduo/test_xml_parser.py
git commit -m "feat: add pinduoduo XML listing parser"
```

## 任务 2：实现 session 落盘

**涉及文件：**

- 新建：`scripts/pinduoduo/_listing_session.py`
- 新建：`tests/pinduoduo/test_listing_session.py`

### 步骤

- [ ] **1. 写失败测试**

在 `tests/pinduoduo/test_listing_session.py` 中覆盖：

- `create_session(...)` 会创建：
  - `data/brands/<brand_slug>/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/`
  - `screens/`
  - `metadata.json`
- `metadata.json` 至少包含：
  - `brand_slug`
  - `platform = "pinduoduo"`
  - `search_keyword`
  - `session_id`
  - `device`
  - `adb_path`
  - `ocr_enabled = false`
  - `charles_session_path`
  - `network_capture_notes`
- `write_screen_text_nodes(...)` 会写出 `screens/0001/ui_text_nodes.csv`。
- `write_session_rows(...)` 会写出 `pinduoduo_listings_raw_session.csv`。
- `write_brand_raw_csv(...)` 会更新品牌级 `pinduoduo_listings_raw.csv`。
- 品牌级 raw CSV 重复写入同一行时，会按 `session_id + screen_index + card_index + raw_title` 去重。

- [ ] **2. 运行测试，确认失败**

```powershell
pytest tests/pinduoduo/test_listing_session.py -v
```

预期：因为 `_listing_session.py` 尚不存在，测试失败。

- [ ] **3. 实现 `_listing_session.py`**

实现以下内容：

```python
OUTPUT_COLUMNS = [
    "brand_slug",
    "platform",
    "search_keyword",
    "session_id",
    "screen_index",
    "card_index",
    "raw_title",
    "raw_price_text",
    "raw_heat_text",
    "raw_service_text",
    "source_text",
    "title_bounds",
    "card_bounds",
    "screenshot_path",
    "xml_path",
    "ocr_path",
    "capture_time",
    "parser_version",
    "notes",
]

DEDUP_COLUMNS = ["session_id", "screen_index", "card_index", "raw_title"]

@dataclass(frozen=True)
class ListingCaptureSession: ...

def current_session_stamp() -> str: ...
def create_session(...) -> ListingCaptureSession: ...
def screen_dir(session, screen_index: int) -> Path: ...
def write_screen_text_nodes(session, *, screen_index: int, nodes: list[TextNode]) -> Path: ...
def write_session_rows(session, rows: list[dict[str, object]]) -> Path: ...
def write_brand_raw_csv(session, rows: list[dict[str, object]]) -> Path: ...
```

实现要点：

- 时间戳使用 `Asia/Shanghai`。
- session id 格式：`YYYYMMDD_HHMMSS_<brand_slug>`。
- CSV 使用 `utf-8-sig`，方便 Excel/WPS 打开。
- 读取已有 CSV 时尝试 `utf-8-sig`、`utf-8`、`gb18030`、`gbk`。
- 不覆盖已有品牌级 raw CSV，而是追加后去重。

- [ ] **4. 再次运行测试，确认通过**

```powershell
pytest tests/pinduoduo/test_listing_session.py -v
```

预期：session 落盘测试全部通过。

- [ ] **5. 提交**

```powershell
git add scripts/pinduoduo/_listing_session.py tests/pinduoduo/test_listing_session.py
git commit -m "feat: add pinduoduo listing session persistence"
```

## 任务 3：实现 ADB wrapper

**涉及文件：**

- 新建：`scripts/pinduoduo/_adb.py`
- 新建：`tests/pinduoduo/test_adb.py`

### 步骤

- [ ] **1. 写失败测试**

在 `tests/pinduoduo/test_adb.py` 中覆盖：

- 显式传入存在的 `adb.exe` 路径时，`resolve_adb_path` 返回该路径。
- 显式传入不存在的路径时，抛出 `FileNotFoundError`。
- `run_adb(config, args)` 会拼出：

```text
<adb_path> -s <device> <args...>
```

- `subprocess.CalledProcessError` 会被转换为 `AdbError`，错误信息来自 stderr。
- `check_device_online(...)` 只在 `adb devices -l` 中出现指定 device 且状态为 `device` 时返回 `True`。

- [ ] **2. 运行测试，确认失败**

```powershell
pytest tests/pinduoduo/test_adb.py -v
```

预期：因为 `_adb.py` 尚不存在，测试失败。

- [ ] **3. 实现 `_adb.py`**

实现以下接口：

```python
DEFAULT_MUMU_ADB_PATH = Path(r"C:\Program Files\Netease\MuMu\nx_device\12.0\shell\adb.exe")
DEFAULT_REMOTE_XML = "/sdcard/pdd_window_dump.xml"
DEFAULT_REMOTE_SCREEN = "/sdcard/pdd_screen.png"

class AdbError(RuntimeError): ...

@dataclass(frozen=True)
class AdbConfig:
    adb_path: Path
    device: str

def resolve_adb_path(explicit_path: str | None = None) -> Path: ...
def run_adb(config: AdbConfig, args: list[str]) -> str: ...
def check_device_online(config: AdbConfig) -> bool: ...
def dump_window_xml(config: AdbConfig, output_path: str | Path, remote_path: str = DEFAULT_REMOTE_XML) -> Path: ...
def capture_screenshot(config: AdbConfig, output_path: str | Path, remote_path: str = DEFAULT_REMOTE_SCREEN) -> Path: ...
```

实现要点：

- 优先使用命令行传入的 `--adb-path`。
- 如果未传入，优先使用当前已验证的 MuMu ADB 路径。
- 再找系统 PATH 中的 `adb`。
- 找不到 ADB 时给出清晰错误。
- `dump_window_xml` 依次执行：
  - `adb -s <device> shell uiautomator dump /sdcard/pdd_window_dump.xml`
  - `adb -s <device> pull /sdcard/pdd_window_dump.xml <local_path>`
- `capture_screenshot` 依次执行：
  - `adb -s <device> shell screencap -p /sdcard/pdd_screen.png`
  - `adb -s <device> pull /sdcard/pdd_screen.png <local_path>`

- [ ] **4. 再次运行测试，确认通过**

```powershell
pytest tests/pinduoduo/test_adb.py -v
```

预期：ADB wrapper 测试全部通过。

- [ ] **5. 提交**

```powershell
git add scripts/pinduoduo/_adb.py tests/pinduoduo/test_adb.py
git commit -m "feat: add pinduoduo ADB wrapper"
```

## 任务 4：实现人工采集 CLI

**涉及文件：**

- 新建：`scripts/pinduoduo/01_capture_listings_manual.py`
- 新建：`tests/pinduoduo/test_capture_cli.py`

### 步骤

- [ ] **1. 写失败测试**

在 `tests/pinduoduo/test_capture_cli.py` 中覆盖：

- `parse_args(...)` 默认设备号为 `127.0.0.1:16384`。
- `--brand-slug`、`--search-keyword`、`--repo-root` 能正确读取。
- 使用 monkeypatch 替换真实 ADB 函数后，`capture_one_screen(...)` 能：
  - 写 `screen.png`
  - 写 `window.xml`
  - 写 `ui_text_nodes.csv`
  - 写 `pinduoduo_listings_raw_session.csv`
  - 写品牌级 `pinduoduo_listings_raw.csv`
- fixture XML 中的一条商品能进入 session CSV 和品牌级 raw CSV。

推荐测试 fixture：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0">
  <node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
    <node index="1" text="【新鲜山东净大葱】山东新鲜大葱" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,820][523,849]" />
    <node index="2" text="10万+人下单后3天内收到货" resource-id="" class="android.widget.TextView" bounds="[14,859][276,884]" />
    <node index="3" text="¥" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,904][29,928]" />
    <node index="4" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,894][48,931]" />
  </node>
</hierarchy>
```

- [ ] **2. 运行测试，确认失败**

```powershell
pytest tests/pinduoduo/test_capture_cli.py -v
```

预期：因为 CLI 文件尚不存在，测试失败。

- [ ] **3. 实现 `01_capture_listings_manual.py`**

实现以下接口：

```python
DEFAULT_DEVICE = "127.0.0.1:16384"

def parse_args(argv: list[str] | None = None) -> argparse.Namespace: ...
def capture_one_screen(*, session: ListingCaptureSession, adb_config: AdbConfig, screen_index: int) -> int: ...
def run_interactive(args: argparse.Namespace) -> None: ...
def main() -> None: ...
```

命令行参数：

- `--brand-slug`：必填，例如 `zhangqiu_dacong`。
- `--search-keyword`：必填，例如 `章丘大葱`。
- `--repo-root`：默认 `.`。
- `--device`：默认 `127.0.0.1:16384`。
- `--adb-path`：默认自动查找。

`capture_one_screen(...)` 流程：

1. 创建当前屏目录，例如 `screens/0001/`。
2. 调用 `capture_screenshot(...)` 写 `screen.png`。
3. 调用 `dump_window_xml(...)` 写 `window.xml`。
4. 读取 XML 并调用 `extract_text_nodes(...)`。
5. 写 `ui_text_nodes.csv`。
6. 调用 `extract_listing_cards(...)`。
7. 写 session CSV。
8. 更新品牌级 raw CSV。
9. 返回当前屏解析出的商品候选数量。

`run_interactive(...)` 流程：

1. 解析 ADB 路径。
2. 检查设备是否在线。
3. 创建 session。
4. 打印：

```text
请确认模拟器已停留在拼多多商品列表页。
按 Enter 采集当前屏，输入 q 结束。
```

5. 用户按 Enter 就采当前屏。
6. 用户输入 `q` 就结束。
7. 每屏采集后提示用户手动滚动到下一屏。

- [ ] **4. 再次运行测试，确认通过**

```powershell
pytest tests/pinduoduo/test_capture_cli.py -v
```

预期：CLI 测试全部通过。

- [ ] **5. 提交**

```powershell
git add scripts/pinduoduo/01_capture_listings_manual.py tests/pinduoduo/test_capture_cli.py
git commit -m "feat: add pinduoduo manual listing capture CLI"
```

## 任务 5：补充拼多多流程文档

**涉及文件：**

- 新建：`docs/pipeline_flow/pinduoduo_pipeline.md`
- 修改：`README.md`

### 步骤

- [ ] **1. 创建 `docs/pipeline_flow/pinduoduo_pipeline.md`**

内容使用中文，至少包含：

```markdown
# 拼多多数据流程

拼多多第一版流程只覆盖搜索结果列表页。用户在安卓模拟器中手动登录、搜索和滚动，脚本负责按屏采集当前可见内容，并保存可复核证据。

## 阶段说明

- `listings/01_raw/sessions/<session_id>/`：一次半自动采集的证据包，包含每屏截图、UI XML、UI 文本节点 CSV 和 session 级 raw CSV。
- `listings/01_raw/pinduoduo_listings_raw.csv`：品牌级列表页 raw 汇总文件，供后续清洗读取。
- `listings/02_clean/`：后续清洗输出目录，第一版采集脚本不写入。
- `listings/03_targets/`：后续商品详情页或评论目标表目录，第一版采集脚本不写入。

## 手动采集流程

1. 打开 MuMu 模拟器，确认拼多多已登录。
2. 在拼多多中搜索品牌关键词，例如 `章丘大葱`。
3. 停留在商品列表页。
4. 运行采集脚本：

```powershell
python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

5. 每次按 Enter 采集当前屏。
6. 采集完成后手动滚动到下一屏，再按 Enter。
7. 输入 `q` 结束 session。

## 证据链

每屏至少保存 `screen.png`、`window.xml`、`ui_text_nodes.csv`。OCR 未配置时流程仍可运行。Charles 抓包只作为旁路观察资料，不是第一版主流程依赖。
```

- [ ] **2. 修改 README**

追加中文说明：

```markdown
## 拼多多半自动列表采集

拼多多第一版采集依赖安卓模拟器中的可见列表页。先在 MuMu 模拟器中打开拼多多、登录并搜索目标关键词，然后运行：

```powershell
python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

脚本每次按 Enter 采集当前屏，用户手动滚动到下一屏。输出位于 `data/brands/<brand_slug>/pipelines/pinduoduo/listings/01_raw/`。
```

- [ ] **3. 提交**

```powershell
git add docs/pipeline_flow/pinduoduo_pipeline.md README.md
git commit -m "docs: document pinduoduo manual capture flow"
```

## 任务 6：自动化验证

**涉及文件：**

- 修改：`docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md`

### 步骤

- [ ] **1. 运行拼多多测试**

```powershell
pytest tests/pinduoduo -v
```

预期：拼多多测试全部通过。

- [ ] **2. 运行淘宝测试，确认没有影响旧流程**

```powershell
pytest tests/taobao -v
```

预期：淘宝测试维持当前状态。若因为既有编码或语法问题失败，只记录失败命令、首个失败测试和首行错误信息，不修改淘宝文件。

- [ ] **3. 记录验证结果**

在本计划底部追加 `## 验证记录`，写入：

- `pytest tests/pinduoduo -v` 的实际结果和测试数量。
- `pytest tests/taobao -v` 的实际结果；如果失败，记录首个失败测试和首行错误信息。

- [ ] **4. 提交验证记录**

```powershell
git add docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md
git commit -m "chore: record pinduoduo capture verification"
```

## 任务 7：MuMu 实机采集验证

**涉及文件：**

- 修改：`docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md`
- 新建：`data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/metadata.json`
- 新建：`data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/screens/0001/screen.png`
- 新建：`data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/screens/0001/window.xml`
- 新建：`data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/screens/0001/ui_text_nodes.csv`
- 新建：`data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/pinduoduo_listings_raw_session.csv`
- 新建：`data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv`

### 步骤

- [ ] **1. 确认模拟器在线**

```powershell
& 'C:\Program Files\Netease\MuMu\nx_device\12.0\shell\adb.exe' devices -l
```

预期：输出包含：

```text
127.0.0.1:16384        device
```

- [ ] **2. 请用户确认页面状态**

对用户说：

```text
请在 MuMu 里确认拼多多仍停留在“章丘大葱”商品列表页。我会采一屏验证，然后你可以决定是否继续采多屏。
```

- [ ] **3. 运行一次单屏采集**

```powershell
python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

交互方式：

- 第一次提示时按 Enter，采一屏。
- 第二次提示时输入 `q`，结束 session。

预期：

- `screens/0001/screen.png` 存在。
- `screens/0001/window.xml` 存在。
- `screens/0001/ui_text_nodes.csv` 存在。
- `pinduoduo_listings_raw_session.csv` 存在。
- `pinduoduo_listings_raw.csv` 存在。

- [ ] **4. 检查 raw CSV**

```powershell
Get-Content data\brands\zhangqiu_dacong\pipelines\pinduoduo\listings\01_raw\pinduoduo_listings_raw.csv -TotalCount 5
```

预期：

- 表头包含 `raw_title`、`raw_price_text`、`raw_heat_text`、`screenshot_path`、`xml_path`。
- 至少一行数据包含拼多多可见商品标题。

- [ ] **5. 记录实机验证结果**

在本计划底部追加 `## MuMu 实机验证记录`，写入：

- `adb devices -l` 中 `127.0.0.1:16384` 的状态。
- CLI 打印的 session id。
- 生成的 session 目录路径。
- 单屏采集后 `pinduoduo_listings_raw.csv` 的数据行数。

- [ ] **6. 提交实机验证记录和样例证据**

```powershell
git add docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw
git commit -m "test: verify pinduoduo manual capture with MuMu"
```

如果截图文件过大，就只提交 CSV/XML 证据，并在验证记录中说明截图留在本地未提交。

## 执行方式选项

计划已中文化。后续实现可以选：

**选项 1：子代理分任务执行（推荐）**  
每个任务交给一个独立执行代理完成，我在每个任务后做代码审查、测试和集成。优点是节奏快、任务边界清楚。

**选项 2：当前会话内逐步执行**  
我在这个会话里按任务顺序实现、测试、提交。优点是上下文集中，适合你希望持续盯着每一步输出。

选定执行方式后，再开始真正写采集脚本。

## 验证记录

记录时间：2026-04-16

- `uv run --with pytest python -m pytest tests/pinduoduo -v`
  - 结果：通过。
  - 测试数量：37 passed。
- `uv run --with pytest python -m pytest tests/taobao -v`
  - 结果：未通过，收集阶段失败。
  - 首个失败测试文件：`tests/taobao/test_listing_cleaner.py`。
  - 首行错误信息：`ModuleNotFoundError: No module named 'pandas'`。
  - 备注：同一轮收集中 `tests/taobao/test_single_brand_sales_study.py` 和 `tests/taobao/test_zhangqiu_cleaner_entrypoint.py` 也因缺少 `pandas` 失败；按计划不修改淘宝文件。

## MuMu 实机验证记录

记录时间：2026-04-16

- `adb devices -l` 中 `127.0.0.1:16384` 的状态：`device`。
- CLI 命令：
  - `python scripts/pinduoduo/01_capture_listings_manual.py --brand-slug zhangqiu_dacong --search-keyword 章丘大葱 --device 127.0.0.1:16384`
- CLI 打印的 session id：`20260416_170650_zhangqiu_dacong`。
- 生成的 session 目录：`data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/20260416_170650_zhangqiu_dacong`。
- 单屏采集结果：解析出 4 条商品候选。
- 单屏证据文件：
  - `screens/0001/screen.png`
  - `screens/0001/window.xml`
  - `screens/0001/ui_text_nodes.csv`
  - `pinduoduo_listings_raw_session.csv`
  - `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv`
- 单屏采集后 `pinduoduo_listings_raw.csv` 的数据行数：4。
