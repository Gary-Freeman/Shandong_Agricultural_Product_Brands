# 拼多多详情页验证 MVP 实施计划

> **给执行代理看的说明：** 按任务逐项执行。需要使用 `superpowers:subagent-driven-development` 或 `superpowers:executing-plans`，并用复选框记录进度。

**目标：** 构建第一版可用的拼多多详情页验证流程：从清洗后的列表样本生成待验证目标，人工打开详情页后脚本采集当前页面，提取初步详情字段，并为评论页文本采集建立同样的 raw 证据结构。

**架构：** 拼多多 App 内操作保持人工完成，脚本只负责生成队列和记录当前页面证据。实现拆成四层：目标表生成、当前页采集、详情字段提取、评论文本提取。第一版不自动点商品、不自动滚动评论。

**技术栈：** Python 标准库、pandas、现有 `scripts.pinduoduo._adb`、现有 XML 文本节点解析器、pytest、PowerShell 友好的 CLI。

---

## 文件结构

- 新建：`scripts/pinduoduo/04_build_detail_targets_core.py`
  - 从清洗列表输出生成 `pinduoduo_detail_targets.csv`。
  - 保留列表页证据路径，并生成稳定的 `target_id`。
- 新建：`scripts/pinduoduo/04_build_detail_targets.py`
  - CLI 包装层，提供符合品牌管线的默认路径。
- 新建：`scripts/pinduoduo/_page_capture.py`
  - 当前页面采集公共工具：截图、XML、UI 文本节点。
  - 依赖 `_adb.py` 和 `_xml_parser.py`。
- 新建：`scripts/pinduoduo/05_capture_detail_manual_core.py`
  - 详情页字段提取和 raw CSV 写入。
  - 可在没有 ADB 的情况下通过文本节点测试。
- 新建：`scripts/pinduoduo/05_capture_detail_manual.py`
  - 手动打开详情页后的当前页采集 CLI。
- 新建：`scripts/pinduoduo/06_capture_comments_manual_core.py`
  - 评论文本提取和 raw CSV 写入。
  - MVP 只采当前屏可见评论，不自动滚动。
- 新建：`scripts/pinduoduo/06_capture_comments_manual.py`
  - 手动打开评论页后的当前页采集 CLI。
- 修改：`docs/pipeline_flow/pinduoduo_pipeline.md`
  - 记录 `listings/03_targets`、`details/01_raw`、`comments/01_raw` 和人工操作顺序。
- 新建测试：
  - `tests/pinduoduo/test_build_detail_targets.py`
  - `tests/pinduoduo/test_page_capture.py`
  - `tests/pinduoduo/test_capture_detail_manual.py`
  - `tests/pinduoduo/test_capture_comments_manual.py`

## 输出结构

```text
data/brands/<brand_slug>/pipelines/pinduoduo/
  listings/03_targets/
    pinduoduo_detail_targets.csv

  details/01_raw/
    pinduoduo_detail_raw.csv
    sessions/<session_id>/
      metadata.json
      pinduoduo_detail_raw_session.csv
      captures/0001/
        screen.png
        window.xml
        ui_text_nodes.csv

  comments/01_raw/
    pinduoduo_comments_raw.csv
    sessions/<session_id>/
      metadata.json
      pinduoduo_comments_raw_session.csv
      captures/0001/
        screen.png
        window.xml
        ui_text_nodes.csv
```

## 目标表字段

```python
DETAIL_TARGET_COLUMNS = [
    "target_id",
    "brand_slug",
    "platform",
    "source_sample",
    "source_row_index",
    "source_session_id",
    "source_screen_index",
    "source_card_index",
    "raw_title",
    "clean_title",
    "raw_price_text",
    "price_value",
    "origin_confidence",
    "exclude_reason",
    "product_form",
    "source_screenshot_path",
    "source_xml_path",
    "source_ocr_path",
    "source_card_bounds",
    "target_status",
    "target_notes",
]
```

## 详情页 raw 字段

```python
DETAIL_RAW_COLUMNS = [
    "target_id",
    "brand_slug",
    "platform",
    "detail_session_id",
    "capture_index",
    "capture_time",
    "detail_title",
    "detail_price_text",
    "detail_seller_text",
    "detail_origin_text",
    "detail_sales_text",
    "detail_service_text",
    "detail_spec_text",
    "detail_comment_summary_text",
    "detail_all_text",
    "source_text_node_count",
    "screenshot_path",
    "xml_path",
    "ui_text_nodes_path",
    "parser_version",
    "notes",
]
```

## 评论 raw 字段

```python
COMMENT_RAW_COLUMNS = [
    "target_id",
    "brand_slug",
    "platform",
    "comment_session_id",
    "capture_index",
    "comment_index",
    "capture_time",
    "comment_text",
    "comment_time_text",
    "comment_sku_text",
    "comment_extra_text",
    "screenshot_path",
    "xml_path",
    "ui_text_nodes_path",
    "parser_version",
    "notes",
]
```

## 任务 1：从清洗列表生成详情页目标表

**涉及文件：**

- 新建：`scripts/pinduoduo/04_build_detail_targets_core.py`
- 新建：`scripts/pinduoduo/04_build_detail_targets.py`
- 新建：`tests/pinduoduo/test_build_detail_targets.py`

- [ ] 编写失败测试，验证：
  - 合并 `pinduoduo_review_sample.csv` 和 `pinduoduo_analysis_sample.csv`。
  - review 目标排在 analysis 目标之前。
  - `target_id` 稳定生成，例如 `tengzhou_malingshu_pdd_review_000001`。
  - 保留 `screenshot_path`、`xml_path`、`ocr_path`、`card_bounds` 等证据字段。
  - CLI 默认路径符合品牌管线。

- [ ] 运行：

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_build_detail_targets.py -q
```

预期：因为 `scripts.pinduoduo.04_build_detail_targets_core` 不存在而失败。

- [ ] 实现 `04_build_detail_targets_core.py`。

核心函数：

```python
build_detail_targets(*, brand_slug: str, clean_dir: Path, output_path: Path) -> Path
```

实现要求：

- 如果 `pinduoduo_review_sample.csv` 不存在，按空表处理。
- 如果 `pinduoduo_analysis_sample.csv` 不存在，按空表处理。
- 输出固定使用 `DETAIL_TARGET_COLUMNS`。
- `target_status` 默认 `pending`。
- `target_notes` 默认空字符串。

- [ ] 实现 `04_build_detail_targets.py`。

CLI 参数：

```text
--brand-slug
--repo-root
--clean-dir
--output
```

默认输出：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/listings/03_targets/pinduoduo_detail_targets.csv
```

- [ ] 重新运行目标表测试，确认通过。

## 任务 2：新增当前页采集公共工具

**涉及文件：**

- 新建：`scripts/pinduoduo/_page_capture.py`
- 新建：`tests/pinduoduo/test_page_capture.py`

- [ ] 编写失败测试，覆盖：
  - `create_page_capture_session` 的目录布局。
  - `metadata.json` 写入。
  - `capture_dir` 创建 `captures/0001/`。
  - `write_text_nodes_csv` 能写入 `ui_text_nodes.csv`。

- [ ] 运行：

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_page_capture.py -q
```

预期：因为 `scripts.pinduoduo._page_capture` 不存在而失败。

- [ ] 实现 `_page_capture.py`。

核心对象：

```python
PageCaptureSession
CapturedPage
```

核心函数：

```python
current_session_stamp()
create_page_capture_session(...)
capture_dir(session, capture_index)
write_text_nodes_csv(capture_directory, nodes)
capture_current_page(config, session, *, capture_index)
```

实现要求：

- `stage_name="details"` 时写入 `details/01_raw/sessions/<session_id>/`。
- `stage_name="comments"` 时写入 `comments/01_raw/sessions/<session_id>/`。
- `capture_current_page` 依次执行截图、XML dump、文本节点解析、文本节点 CSV 写入。

- [ ] 重新运行当前页采集测试，确认通过。

## 任务 3：提取详情页字段

**涉及文件：**

- 新建：`scripts/pinduoduo/05_capture_detail_manual_core.py`
- 新建：`scripts/pinduoduo/05_capture_detail_manual.py`
- 新建：`tests/pinduoduo/test_capture_detail_manual.py`

- [ ] 编写失败测试，覆盖：
  - 从当前页文本中提取标题、价格、店铺、产地/发货地、销量、服务、规格、评价摘要。
  - `write_detail_rows` 同时追加 session 级 raw 和品牌级 raw。

- [ ] 运行：

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_capture_detail_manual.py -q
```

预期：因为 `scripts.pinduoduo.05_capture_detail_manual_core` 不存在而失败。

- [ ] 实现 `05_capture_detail_manual_core.py`。

核心函数：

```python
extract_detail_fields(texts)
write_detail_rows(session, rows)
```

提取规则：

- 价格：识别 `￥`、`¥`、`券后` 等价格文本。
- 产地/发货地：优先匹配 `产地`、`发货`、`原产`、`所在地`；没有显式标签时再匹配地域词。
- 店铺：匹配 `店`、`旗舰店`、`专营店`、`企业店`。
- 销量：匹配 `已拼`、`人拼`、`已售`、`销量`、`付款`。
- 服务：匹配 `退货包运费`、`坏了包赔`、`包邮`、`极速退款`、`先用后付`。
- 规格：匹配 `规格`、`净含量`、`重量`、`斤`、`kg`、`克`、`袋装`、`箱装`。
- 评价摘要：匹配 `评价`、`评论`、`好评`、`追评`。
- `detail_all_text` 保存当前页所有可见文本，用 ` | ` 拼接。

- [ ] 实现 `05_capture_detail_manual.py`。

CLI 参数：

```text
--brand-slug
--target-id
--device
--adb-path
--repo-root
--notes
```

运行逻辑：

- 自动解析 ADB 路径。
- 如果设备未在线，先尝试 `adb connect`。
- 仍未在线则退出并提示。
- 创建 details session。
- 采当前页。
- 提取详情字段。
- 写 session raw 和品牌 raw。

- [ ] 重新运行详情页测试，确认通过。

## 任务 4：采集当前屏可见评论文本

**涉及文件：**

- 新建：`scripts/pinduoduo/06_capture_comments_manual_core.py`
- 新建：`scripts/pinduoduo/06_capture_comments_manual.py`
- 新建：`tests/pinduoduo/test_capture_comments_manual.py`

- [ ] 编写失败测试，验证：
  - 过滤首页、搜索、购物车、商品评价等导航噪声。
  - 识别评论正文。
  - 识别评论时间。
  - 识别规格或已选 SKU 文本。

- [ ] 运行：

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_capture_comments_manual.py -q
```

预期：因为 `scripts.pinduoduo.06_capture_comments_manual_core` 不存在而失败。

- [ ] 实现 `06_capture_comments_manual_core.py`。

核心函数：

```python
extract_visible_comment_rows(...)
write_comment_rows(session_csv_path, brand_raw_csv_path, rows)
```

实现要求：

- `NAVIGATION_TEXTS` 过滤常见导航和页签文本。
- `DATE_RE` 识别 `2026-04-17` 这类时间文本。
- `规格`、`已选`、`颜色`、`口味` 开头的文本进入 `comment_sku_text`。
- 长度大于等于 8 且非噪声的文本进入 `comment_text` 候选。

- [ ] 实现 `06_capture_comments_manual.py`。

结构复用 `05_capture_detail_manual.py`，差异：

```python
stage_name="comments"
session_kind="comments"
core = importlib.import_module("scripts.pinduoduo.06_capture_comments_manual_core")
```

- [ ] 重新运行评论测试，确认通过。

## 任务 5：更新拼多多流程文档

**涉及文件：**

- 修改：`docs/pipeline_flow/pinduoduo_pipeline.md`

- [ ] 新增章节：`详情页验证与评论采集 MVP`。

内容需包含目标表生成命令：

```powershell
uv run python scripts/pinduoduo/04_build_detail_targets.py --brand-slug tengzhou_malingshu
```

详情页采集命令：

```powershell
uv run python scripts/pinduoduo/05_capture_detail_manual.py `
  --brand-slug tengzhou_malingshu `
  --target-id tengzhou_malingshu_pdd_review_000001 `
  --device 127.0.0.1:16384
```

评论页采集命令：

```powershell
uv run python scripts/pinduoduo/06_capture_comments_manual.py `
  --brand-slug tengzhou_malingshu `
  --target-id tengzhou_malingshu_pdd_review_000001 `
  --device 127.0.0.1:16384
```

说明第一版不自动点击商品、不自动滚动评论，只记录当前页面截图、XML、可见文本节点和初步结构化字段。

- [ ] 检查文档：

```powershell
rg -n "详情页验证与评论采集 MVP|04_build_detail_targets|05_capture_detail_manual|06_capture_comments_manual" docs/pipeline_flow/pinduoduo_pipeline.md
```

预期：四个关键词都能搜到。

## 任务 6：MVP 验证

- [ ] 运行新增测试：

```powershell
uv run --group dev python -m pytest `
  tests/pinduoduo/test_build_detail_targets.py `
  tests/pinduoduo/test_page_capture.py `
  tests/pinduoduo/test_capture_detail_manual.py `
  tests/pinduoduo/test_capture_comments_manual.py `
  -q
```

预期：全部通过。

- [ ] 运行完整拼多多测试：

```powershell
uv run --group dev python -m pytest tests/pinduoduo -q
```

预期：全部通过。

- [ ] 生成真实滕州马铃薯详情页目标表：

```powershell
uv run python scripts/pinduoduo/04_build_detail_targets.py --brand-slug tengzhou_malingshu
```

预期生成：

```text
data/brands/tengzhou_malingshu/pipelines/pinduoduo/listings/03_targets/pinduoduo_detail_targets.csv
```

- [ ] 查看前五个目标：

```powershell
@'
from pathlib import Path
import pandas as pd
p = Path("data/brands/tengzhou_malingshu/pipelines/pinduoduo/listings/03_targets/pinduoduo_detail_targets.csv")
df = pd.read_csv(p, encoding="utf-8-sig")
print(df[["target_id", "source_sample", "raw_title", "origin_confidence", "exclude_reason"]].head(5).to_string(index=False))
'@ | uv run python -
```

预期：review 目标排在 analysis 目标之前。

- [ ] 人工打开一个拼多多商品详情页后，做 live smoke test：

```powershell
uv run python scripts/pinduoduo/05_capture_detail_manual.py `
  --brand-slug tengzhou_malingshu `
  --target-id tengzhou_malingshu_pdd_review_000001 `
  --device 127.0.0.1:16384 `
  --notes "manual smoke test"
```

预期：

- `data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw/sessions/` 下出现新 session。
- `captures/0001/` 内存在 `screen.png`、`window.xml`、`ui_text_nodes.csv`。
- `pinduoduo_detail_raw.csv` 新增一行。
- `detail_all_text` 非空。

## 自检记录

- 覆盖范围：目标表生成、详情页采集、详情字段提取、当前屏评论文本采集、文档和测试。
- 有意不做：自动打开商品、自动滚动评论、接口抓包。
- 命名一致性：`target_id`、`brand_slug`、`session_id`、`capture_index`、路径字段和 `parser_version` 在目标表、详情 raw、评论 raw 中保持一致。
