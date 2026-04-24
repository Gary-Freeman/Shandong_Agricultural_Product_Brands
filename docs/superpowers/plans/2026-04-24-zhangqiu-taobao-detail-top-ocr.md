# Zhangqiu Taobao Detail Top OCR Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a first-pass OCR pipeline that reads the 2026-04-23 Zhangqiu Taobao manual detail screenshots, extracts only top-of-detail product information, and writes reviewable CSV outputs.

**Architecture:** Reuse the existing manual screenshot session as the immutable source. Run RapidOCR on full `*_detail_01.jpg` images, persist all OCR blocks for audit, then apply lightweight rules to blocks above the review/detail content boundary to produce a field-level CSV. Keep the OCR output separate from existing Taobao listing/comment tables because this screenshot batch is a new independent sample.

**Tech Stack:** Python 3.11, `rapidocr_onnxruntime`, standard-library `csv` and `json`, pytest, PowerShell verification commands.

---

## 文件结构

- Create: `scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py`
  - 职责：纯函数核心。把 RapidOCR 结果转换成文本块、读取截图 manifest、定位详情页顶部文本区、抽取字段、写 CSV/metadata。
- Create: `scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py`
  - 职责：命令行入口。读取已有 session，创建 OCR 引擎，逐张处理 `detail` 截图，调用 core 写结果。
- Create: `tests/taobao/test_detail_top_ocr.py`
  - 职责：测试核心规则，不跑真实 OCR，使用手写 OCR block 覆盖字段抽取和输出写入。
- Create: `tests/taobao/test_detail_top_ocr_cli.py`
  - 职责：测试 CLI 默认输出目录、manifest 读取、OCR 引擎 mock、`max_images` 限制。
- Output directory: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/`
  - 职责：保存这批详情页顶部 OCR 派生数据。
- Output file: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/ocr_text_by_screenshot.csv`
  - 职责：保存所有 detail 截图的整图 OCR 文本块，便于人工复核。
- Output file: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv`
  - 职责：保存字段级详情页顶部主信息。
- Output file: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/metadata.json`
  - 职责：保存 OCR 引擎、源 session、阈值、图片数量、字段版本等元数据。
- Output files: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/screens/<sample_group>/ocr.txt`
  - 职责：每张 detail 截图的 OCR 原文，便于打开单独看。
- Do not modify: `data/master/brands_master.csv`
- Do not modify: `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`
- Do not modify: `data/brands/zhangqiu_dacong/pipelines/taobao/comments/`

## 输出字段

`ocr_text_by_screenshot.csv` columns:

```text
source_session_id,sample_group,page_type,capture_index,block_index,text,confidence,bounds,left,top,right,bottom,center_x,center_y,screenshot_path
```

`taobao_detail_top_raw_ocr.csv` columns:

```text
brand_slug,brand_name,platform,source_session_id,sample_group,screenshot_file,screenshot_path,ocr_path,raw_title,raw_shop_platform_badge,raw_price_text,raw_subsidy_text,raw_sales_text,raw_delivery_text,raw_sku_options_text,raw_sku_option_count_text,raw_shop_name,raw_shop_fans_text,raw_shop_score_text,raw_shop_product_quality_text,raw_shop_logistics_speed_text,raw_shop_service_score_text,raw_shop_service_guarantee_text,raw_service_text,top_source_text,parser_version,notes
```

字段含义：

- `raw_title`: 商品标题，优先取价格区后、服务区前的最长标题候选。
- `raw_shop_platform_badge`: 商品标题附近的店铺归属标识，如 `淘宝`、`天猫`。
- `raw_price_text`: 主价格文本，如 `券后￥28.47`、`￥23.8`。
- `raw_subsidy_text`: 平台补贴、券、立减相关文本。
- `raw_sales_text`: 销量/已售相关文本，如 `已售 1万+`。
- `raw_delivery_text`: 发货/产地/配送文本，如 `山东济南`、`快递: 免运费`。
- `raw_sku_options_text`: 顶部规格选择区可见的规格文本，如 `1斤 特级去皮... | 2斤 特级去皮...`。
- `raw_sku_option_count_text`: 顶部规格选择区可见的规格数量文本，如 `共5款`。
- `raw_shop_name`: 店铺名，第一版优先取 `进店逛逛` 附近或店铺信息区上方文本。
- `raw_shop_fans_text`: 店铺粉丝数文本，如 `36.8万粉丝`。
- `raw_shop_score_text`: 店铺评分总览文本，保留 OCR 原文。
- `raw_shop_product_quality_text`: 店铺宝贝质量评分文本，如 `宝贝质量 4.6 中`。
- `raw_shop_logistics_speed_text`: 店铺物流速度评分文本，如 `物流速度 4.9 高`。
- `raw_shop_service_score_text`: 店铺服务保障/服务态度评分文本。
- `raw_shop_service_guarantee_text`: 店铺服务保障相关原文，和商品服务承诺分开保存。
- `raw_service_text`: 商品层面的服务承诺文本，如 `7天无理由退换`、`假一赔四`、`不支持7天无理由`。
- `top_source_text`: 参与字段解析的顶部文本块串联，不包含评价区和长图宣传文案。
- `notes`: 记录 `missing_title`、`missing_price`、`missing_shop` 等可人工复核的提示。

---

### Task 1: 创建核心数据结构和 OCR block 规范化

**Files:**
- Create: `scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py`
- Test: `tests/taobao/test_detail_top_ocr.py`

- [ ] **Step 1: 写失败测试，覆盖 OCR 结果到 block 的转换**

Create `tests/taobao/test_detail_top_ocr.py` with this first test:

```python
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path


def load_core_module():
    return importlib.import_module("scripts.taobao.05_extract_detail_top_from_screenshots_ocr_core")


def test_ocr_result_to_blocks_filters_confidence_and_normalizes_geometry():
    core = load_core_module()

    blocks = core.ocr_result_to_blocks(
        source_session_id="20260423_taobao_search_filtered_recapture",
        sample_group="01",
        page_type="detail",
        capture_index="01",
        screenshot_path="screenshots/01_detail_01.jpg",
        ocr_result=[
            [[[10.2, 20.8], [100.4, 20.1], [100.9, 50.5], [10.1, 50.2]], " 券后￥28.47 ", 0.98],
            [[[1, 1], [9, 1], [9, 9], [1, 9]], "低置信", 0.20],
        ],
        min_confidence=0.5,
    )

    assert len(blocks) == 1
    assert blocks[0].source_session_id == "20260423_taobao_search_filtered_recapture"
    assert blocks[0].sample_group == "01"
    assert blocks[0].page_type == "detail"
    assert blocks[0].capture_index == "01"
    assert blocks[0].block_index == 1
    assert blocks[0].text == "券后￥28.47"
    assert blocks[0].confidence == 0.98
    assert blocks[0].bounds == "[10,20][101,50]"
    assert blocks[0].center_x == 55.5
    assert blocks[0].center_y == 35.0
```

- [ ] **Step 2: 运行单测，确认失败是模块不存在**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_ocr_result_to_blocks_filters_confidence_and_normalizes_geometry -v
```

Expected:

```text
ModuleNotFoundError: No module named 'scripts.taobao.05_extract_detail_top_from_screenshots_ocr_core'
```

- [ ] **Step 3: 创建 core 模块并实现 block 转换**

Create `scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py` with these definitions:

```python
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Iterable


PARSER_VERSION = "taobao_detail_top_ocr_v1"
PLATFORM = "taobao"
DETAIL_PAGE_TYPE = "detail"

OCR_BLOCK_COLUMNS = [
    "source_session_id",
    "sample_group",
    "page_type",
    "capture_index",
    "block_index",
    "text",
    "confidence",
    "bounds",
    "left",
    "top",
    "right",
    "bottom",
    "center_x",
    "center_y",
    "screenshot_path",
]

DETAIL_TOP_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "screenshot_file",
    "screenshot_path",
    "ocr_path",
    "raw_title",
    "raw_shop_platform_badge",
    "raw_price_text",
    "raw_subsidy_text",
    "raw_sales_text",
    "raw_delivery_text",
    "raw_sku_options_text",
    "raw_sku_option_count_text",
    "raw_shop_name",
    "raw_shop_fans_text",
    "raw_shop_score_text",
    "raw_shop_product_quality_text",
    "raw_shop_logistics_speed_text",
    "raw_shop_service_score_text",
    "raw_shop_service_guarantee_text",
    "raw_service_text",
    "top_source_text",
    "parser_version",
    "notes",
]


@dataclass(frozen=True, slots=True)
class OcrBlock:
    source_session_id: str
    sample_group: str
    page_type: str
    capture_index: str
    block_index: int
    text: str
    confidence: float
    left: int
    top: int
    right: int
    bottom: int
    screenshot_path: str

    @property
    def bounds(self) -> str:
        return f"[{self.left},{self.top}][{self.right},{self.bottom}]"

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

    @property
    def center_y(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass(frozen=True, slots=True)
class ScreenshotManifestRecord:
    sample_group: str
    page_type: str
    capture_index: str
    file_name: str
    relative_path: str
    brand_slug: str
    brand_name: str
    platform: str
    source_batch: str


@dataclass(frozen=True, slots=True)
class OcrOutputPaths:
    blocks_csv: Path
    detail_csv: Path
    metadata_json: Path


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def ocr_result_to_blocks(
    *,
    source_session_id: str,
    sample_group: str,
    page_type: str,
    capture_index: str,
    screenshot_path: str,
    ocr_result: Iterable[object] | None,
    min_confidence: float = 0.0,
) -> list[OcrBlock]:
    blocks: list[OcrBlock] = []
    for item in ocr_result or []:
        try:
            points, text, confidence = item
            xs = [float(point[0]) for point in points]
            ys = [float(point[1]) for point in points]
            confidence_value = float(confidence)
        except (TypeError, ValueError, IndexError):
            continue
        if confidence_value < min_confidence:
            continue
        clean = clean_text(str(text))
        if not clean:
            continue
        blocks.append(
            OcrBlock(
                source_session_id=source_session_id,
                sample_group=sample_group,
                page_type=page_type,
                capture_index=capture_index,
                block_index=len(blocks) + 1,
                text=clean,
                confidence=confidence_value,
                left=round(min(xs)),
                top=round(min(ys)),
                right=round(max(xs)),
                bottom=round(max(ys)),
                screenshot_path=screenshot_path,
            )
        )
    return blocks
```

- [ ] **Step 4: 运行单测，确认通过**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_ocr_result_to_blocks_filters_confidence_and_normalizes_geometry -v
```

Expected:

```text
1 passed
```

- [ ] **Step 5: 提交 Task 1**

Run:

```powershell
git add scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py tests/taobao/test_detail_top_ocr.py
git commit -m "feat: add taobao detail OCR block model"
```

Expected: commit succeeds and only the two listed files are staged.

---

### Task 2: 读取 manifest，只选择 detail 截图

**Files:**
- Modify: `scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py`
- Modify: `tests/taobao/test_detail_top_ocr.py`

- [ ] **Step 1: 写失败测试，覆盖 manifest 读取和 detail 过滤**

Append this test to `tests/taobao/test_detail_top_ocr.py`:

```python
def test_read_detail_manifest_records_keeps_only_detail_rows(tmp_path: Path):
    core = load_core_module()
    manifest = tmp_path / "screenshot_manifest.csv"
    with manifest.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "sample_group",
                "page_type",
                "capture_index",
                "file_name",
                "relative_path",
                "brand_slug",
                "brand_name",
                "platform",
                "capture_method",
                "source_batch",
                "notes",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "sample_group": "01",
                "page_type": "detail",
                "capture_index": "01",
                "file_name": "01_detail_01.jpg",
                "relative_path": "screenshots/01_detail_01.jpg",
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "platform": "taobao",
                "capture_method": "manual_screenshot",
                "source_batch": "20260423_taobao_search_filtered_recapture",
                "notes": "",
            }
        )
        writer.writerow(
            {
                "sample_group": "01",
                "page_type": "comment",
                "capture_index": "01",
                "file_name": "01_comment_01.jpg",
                "relative_path": "screenshots/01_comment_01.jpg",
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "platform": "taobao",
                "capture_method": "manual_screenshot",
                "source_batch": "20260423_taobao_search_filtered_recapture",
                "notes": "",
            }
        )

    records = core.read_detail_manifest_records(manifest)

    assert len(records) == 1
    assert records[0].sample_group == "01"
    assert records[0].page_type == "detail"
    assert records[0].file_name == "01_detail_01.jpg"
    assert records[0].relative_path == "screenshots/01_detail_01.jpg"
```

- [ ] **Step 2: 运行测试，确认失败是函数不存在**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_read_detail_manifest_records_keeps_only_detail_rows -v
```

Expected:

```text
AttributeError: module 'scripts.taobao.05_extract_detail_top_from_screenshots_ocr_core' has no attribute 'read_detail_manifest_records'
```

- [ ] **Step 3: 实现 manifest 读取函数**

Append this function to the core module:

```python
def read_detail_manifest_records(manifest_path: Path) -> list[ScreenshotManifestRecord]:
    manifest_path = Path(manifest_path)
    records: list[ScreenshotManifestRecord] = []
    with manifest_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if clean_text(row.get("page_type", "")).lower() != DETAIL_PAGE_TYPE:
                continue
            records.append(
                ScreenshotManifestRecord(
                    sample_group=clean_text(row["sample_group"]),
                    page_type=clean_text(row["page_type"]).lower(),
                    capture_index=clean_text(row["capture_index"]),
                    file_name=clean_text(row["file_name"]),
                    relative_path=clean_text(row["relative_path"]),
                    brand_slug=clean_text(row["brand_slug"]),
                    brand_name=clean_text(row["brand_name"]),
                    platform=clean_text(row["platform"]),
                    source_batch=clean_text(row["source_batch"]),
                )
            )
    records.sort(key=lambda record: (record.sample_group, record.capture_index, record.file_name))
    return records
```

- [ ] **Step 4: 运行测试，确认通过**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_read_detail_manifest_records_keeps_only_detail_rows -v
```

Expected:

```text
1 passed
```

- [ ] **Step 5: 提交 Task 2**

Run:

```powershell
git add scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py tests/taobao/test_detail_top_ocr.py
git commit -m "feat: read taobao detail screenshot manifest"
```

Expected: commit succeeds.

---

### Task 3: 抽取顶部主信息字段

**Files:**
- Modify: `scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py`
- Modify: `tests/taobao/test_detail_top_ocr.py`

- [ ] **Step 1: 写失败测试，覆盖顶部边界和字段抽取**

Append this test:

```python
def test_extract_detail_top_fields_stops_before_review_and_detail_content():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "天猫", 0.99, 20, 875, 80, 910, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "券后￥28.47", 0.99, 20, 920, 220, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 3, "补贴优惠共减5.43", 0.98, 230, 920, 520, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 4, "已售 1万+", 0.98, 530, 920, 700, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 5, "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97, 20, 990, 710, 1060, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 6, "山东济南", 0.96, 20, 1240, 150, 1280, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 7, "快递: 免运费", 0.96, 160, 1240, 330, 1280, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 8, "7天无理由退换", 0.95, 20, 1320, 230, 1360, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 9, "1斤 特级去皮...", 0.94, 20, 1430, 210, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 10, "2斤 特级去皮...", 0.94, 230, 1430, 420, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 11, "共5款", 0.94, 610, 1430, 710, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 12, "绿参食品专营店", 0.96, 20, 1650, 260, 1690, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 13, "36.8万粉丝", 0.96, 280, 1650, 430, 1690, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 14, "宝贝质量 4.6 中", 0.96, 20, 1710, 210, 1750, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 15, "物流速度 4.9 高", 0.96, 230, 1710, 420, 1750, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 16, "服务保障 4.8 高", 0.96, 440, 1710, 630, 1750, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 17, "评价·6000+", 0.99, 20, 1780, 220, 1820, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 18, "产品参数", 0.99, 20, 5000, 220, 5050, "screenshots/01_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_price_text"] == "券后￥28.47"
    assert row["raw_shop_platform_badge"] == "天猫"
    assert row["raw_subsidy_text"] == "补贴优惠共减5.43"
    assert row["raw_sales_text"] == "已售 1万+"
    assert row["raw_title"] == "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头"
    assert row["raw_delivery_text"] == "山东济南 | 快递: 免运费"
    assert row["raw_sku_options_text"] == "1斤 特级去皮... | 2斤 特级去皮..."
    assert row["raw_sku_option_count_text"] == "共5款"
    assert row["raw_service_text"] == "7天无理由退换"
    assert row["raw_shop_name"] == "绿参食品专营店"
    assert row["raw_shop_fans_text"] == "36.8万粉丝"
    assert row["raw_shop_score_text"] == "宝贝质量 4.6 中 | 物流速度 4.9 高 | 服务保障 4.8 高"
    assert row["raw_shop_product_quality_text"] == "宝贝质量 4.6 中"
    assert row["raw_shop_logistics_speed_text"] == "物流速度 4.9 高"
    assert row["raw_shop_service_score_text"] == "服务保障 4.8 高"
    assert row["raw_shop_service_guarantee_text"] == "服务保障 4.8 高"
    assert "评价·6000+" not in row["top_source_text"]
    assert "产品参数" not in row["top_source_text"]
    assert row["notes"] == ""
```

- [ ] **Step 2: 运行测试，确认失败是函数不存在**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_extract_detail_top_fields_stops_before_review_and_detail_content -v
```

Expected:

```text
AttributeError: module 'scripts.taobao.05_extract_detail_top_from_screenshots_ocr_core' has no attribute 'extract_detail_top_record'
```

- [ ] **Step 3: 实现字段抽取规则**

Append these helpers to the core module:

```python
PRICE_RE = re.compile(r"(?:券后|券后价|到手价)?\s*[￥¥]\s*\d+(?:\.\d+)?")
SALES_RE = re.compile(r"(?:已售|已卖|销量)\s*[\d.]+万?\+?")
SHOP_PLATFORM_BADGES = ("淘宝", "天猫")
STOP_MARKERS = ("评价", "问大家", "店铺推荐", "宝贝详情", "产品参数")
SUBSIDY_MARKERS = ("补贴", "优惠", "券", "立减", "百亿")
SERVICE_MARKERS = ("7天无理由", "假一赔", "退货", "极速退款", "坏单包退", "不支持7天无理由")
DELIVERY_MARKERS = ("山东", "济南", "快递", "免运费", "发货", "产地")
SHOP_MARKERS = ("旗舰店", "专营店", "店", "进店")
SHOP_SCORE_MARKERS = ("宝贝质量", "物流速度", "服务保障", "服务态度")
SHOP_FANS_RE = re.compile(r"[\d.]+万?粉丝")
SKU_COUNT_RE = re.compile(r"共\s*\d+\s*款")
SKU_OPTION_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:斤|kg|KG|克|g|G)")


def _ordered_blocks(blocks: Iterable[OcrBlock]) -> list[OcrBlock]:
    return sorted(list(blocks), key=lambda item: (item.top, item.left, item.block_index))


def _top_blocks(blocks: Iterable[OcrBlock]) -> list[OcrBlock]:
    ordered = _ordered_blocks(blocks)
    stop_top: int | None = None
    for block in ordered:
        if block.top < 700:
            continue
        if any(marker in block.text for marker in STOP_MARKERS):
            stop_top = block.top
            break
    if stop_top is None:
        stop_top = 1900
    return [block for block in ordered if block.top < stop_top and block.top <= 1900]


def _join_unique_texts(texts: Iterable[str]) -> str:
    seen: set[str] = set()
    parts: list[str] = []
    for text in texts:
        clean = clean_text(text)
        if clean and clean not in seen:
            parts.append(clean)
            seen.add(clean)
    return " | ".join(parts)


def _first_matching_text(blocks: Iterable[OcrBlock], pattern: re.Pattern[str]) -> str:
    for block in _ordered_blocks(blocks):
        match = pattern.search(block.text)
        if match:
            return clean_text(match.group(0))
    return ""


def _texts_containing(blocks: Iterable[OcrBlock], markers: tuple[str, ...]) -> list[str]:
    return [block.text for block in _ordered_blocks(blocks) if any(marker in block.text for marker in markers)]


def _first_text_containing(blocks: Iterable[OcrBlock], markers: tuple[str, ...]) -> str:
    for block in _ordered_blocks(blocks):
        if any(marker in block.text for marker in markers):
            return block.text
    return ""


def _shop_platform_badge(blocks: Iterable[OcrBlock]) -> str:
    for block in _ordered_blocks(blocks):
        text = clean_text(block.text)
        if text in SHOP_PLATFORM_BADGES:
            return text
    return ""


def _sku_option_texts(blocks: Iterable[OcrBlock]) -> list[str]:
    return [
        block.text
        for block in _ordered_blocks(blocks)
        if SKU_OPTION_RE.search(block.text) and not SKU_COUNT_RE.search(block.text)
    ]


def _sku_count_text(blocks: Iterable[OcrBlock]) -> str:
    for block in _ordered_blocks(blocks):
        match = SKU_COUNT_RE.search(block.text)
        if match:
            return clean_text(match.group(0))
    return ""


def _title_text(blocks: list[OcrBlock], price_text: str) -> str:
    candidates: list[str] = []
    for block in _ordered_blocks(blocks):
        text = block.text
        if text in SHOP_PLATFORM_BADGES:
            continue
        if text == price_text:
            continue
        if PRICE_RE.search(text) or SALES_RE.search(text):
            continue
        if SKU_OPTION_RE.search(text) or SKU_COUNT_RE.search(text) or SHOP_FANS_RE.search(text):
            continue
        if any(
            marker in text
            for marker in (*SUBSIDY_MARKERS, *SERVICE_MARKERS, *DELIVERY_MARKERS, *SHOP_MARKERS, *SHOP_SCORE_MARKERS)
        ):
            continue
        if len(text) >= 12:
            candidates.append(text)
    if not candidates:
        return ""
    return max(candidates, key=len)


def _shop_text(blocks: list[OcrBlock]) -> str:
    shop_candidates = [
        block.text
        for block in _ordered_blocks(blocks)
        if any(marker in block.text for marker in SHOP_MARKERS) and len(block.text) >= 4
    ]
    for text in shop_candidates:
        if "进店" not in text and "店铺" not in text:
            return text
    return shop_candidates[0] if shop_candidates else ""


def _shop_fans_text(blocks: Iterable[OcrBlock]) -> str:
    return _first_matching_text(blocks, SHOP_FANS_RE)


def _shop_score_text(blocks: Iterable[OcrBlock]) -> str:
    return _join_unique_texts(_texts_containing(blocks, SHOP_SCORE_MARKERS))


def _notes_for_row(row: dict[str, str]) -> str:
    notes: list[str] = []
    if not row["raw_title"]:
        notes.append("missing_title")
    if not row["raw_price_text"]:
        notes.append("missing_price")
    if not row["raw_shop_name"]:
        notes.append("missing_shop")
    return "; ".join(notes)


def extract_detail_top_record(
    record: ScreenshotManifestRecord,
    blocks: Iterable[OcrBlock],
    *,
    ocr_path: str,
) -> dict[str, str]:
    top_blocks = _top_blocks(blocks)
    price_text = _first_matching_text(top_blocks, PRICE_RE)
    row = {
        "brand_slug": record.brand_slug,
        "brand_name": record.brand_name,
        "platform": PLATFORM,
        "source_session_id": record.source_batch,
        "sample_group": record.sample_group,
        "screenshot_file": record.file_name,
        "screenshot_path": record.relative_path,
        "ocr_path": ocr_path,
        "raw_title": _title_text(top_blocks, price_text),
        "raw_shop_platform_badge": _shop_platform_badge(top_blocks),
        "raw_price_text": price_text,
        "raw_subsidy_text": _join_unique_texts(_texts_containing(top_blocks, SUBSIDY_MARKERS)),
        "raw_sales_text": _first_matching_text(top_blocks, SALES_RE),
        "raw_delivery_text": _join_unique_texts(_texts_containing(top_blocks, DELIVERY_MARKERS)),
        "raw_sku_options_text": _join_unique_texts(_sku_option_texts(top_blocks)),
        "raw_sku_option_count_text": _sku_count_text(top_blocks),
        "raw_shop_name": _shop_text(top_blocks),
        "raw_shop_fans_text": _shop_fans_text(top_blocks),
        "raw_shop_score_text": _shop_score_text(top_blocks),
        "raw_shop_product_quality_text": _first_text_containing(top_blocks, ("宝贝质量",)),
        "raw_shop_logistics_speed_text": _first_text_containing(top_blocks, ("物流速度",)),
        "raw_shop_service_score_text": _first_text_containing(top_blocks, ("服务保障", "服务态度")),
        "raw_shop_service_guarantee_text": _first_text_containing(top_blocks, ("服务保障",)),
        "raw_service_text": _join_unique_texts(_texts_containing(top_blocks, SERVICE_MARKERS)),
        "top_source_text": _join_unique_texts(block.text for block in top_blocks),
        "parser_version": PARSER_VERSION,
        "notes": "",
    }
    row["notes"] = _notes_for_row(row)
    return row
```

- [ ] **Step 4: 运行测试，确认通过**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_extract_detail_top_fields_stops_before_review_and_detail_content -v
```

Expected:

```text
1 passed
```

- [ ] **Step 5: 运行核心测试文件**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py -v
```

Expected:

```text
3 passed
```

- [ ] **Step 6: 提交 Task 3**

Run:

```powershell
git add scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py tests/taobao/test_detail_top_ocr.py
git commit -m "feat: extract taobao detail top OCR fields"
```

Expected: commit succeeds.

---

### Task 4: 写出 CSV、OCR 文本和 metadata

**Files:**
- Modify: `scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py`
- Modify: `tests/taobao/test_detail_top_ocr.py`

- [ ] **Step 1: 写失败测试，覆盖输出文件**

Append this test:

```python
def test_write_outputs_creates_blocks_detail_rows_ocr_text_and_metadata(tmp_path: Path):
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "券后￥28.47", 0.99, 20, 920, 220, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97, 20, 990, 710, 1060, "screenshots/01_detail_01.jpg"),
    ]
    detail_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "screenshot_file": "01_detail_01.jpg",
            "screenshot_path": "screenshots/01_detail_01.jpg",
            "ocr_path": "screens/01/ocr.txt",
            "raw_title": "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头",
            "raw_shop_platform_badge": "天猫",
            "raw_price_text": "券后￥28.47",
            "raw_subsidy_text": "",
            "raw_sales_text": "",
            "raw_delivery_text": "",
            "raw_sku_options_text": "1斤 特级去皮... | 2斤 特级去皮...",
            "raw_sku_option_count_text": "共5款",
            "raw_shop_name": "",
            "raw_shop_fans_text": "",
            "raw_shop_score_text": "",
            "raw_shop_product_quality_text": "",
            "raw_shop_logistics_speed_text": "",
            "raw_shop_service_score_text": "",
            "raw_shop_service_guarantee_text": "",
            "raw_service_text": "",
            "top_source_text": "券后￥28.47 | 山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头",
            "parser_version": "taobao_detail_top_ocr_v1",
            "notes": "missing_shop",
        }
    ]

    written = core.write_ocr_outputs(
        output_dir=tmp_path / "detail_top" / "20260423_taobao_search_filtered_recapture",
        ocr_blocks=blocks,
        detail_rows=detail_rows,
        metadata={
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "brand_slug": "zhangqiu_dacong",
            "ocr_engine": "rapidocr_onnxruntime",
            "detail_image_count": 1,
        },
    )

    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    detail_csv_rows = list(csv.DictReader(written.detail_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))
    ocr_text = (written.detail_csv.parent / "screens" / "01" / "ocr.txt").read_text(encoding="utf-8")

    assert block_rows[0]["text"] == "券后￥28.47"
    assert detail_csv_rows[0]["raw_price_text"] == "券后￥28.47"
    assert detail_csv_rows[0]["notes"] == "missing_shop"
    assert metadata["brand_slug"] == "zhangqiu_dacong"
    assert "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头" in ocr_text
```

- [ ] **Step 2: 运行测试，确认失败是函数不存在**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_write_outputs_creates_blocks_detail_rows_ocr_text_and_metadata -v
```

Expected:

```text
AttributeError: module 'scripts.taobao.05_extract_detail_top_from_screenshots_ocr_core' has no attribute 'write_ocr_outputs'
```

- [ ] **Step 3: 实现输出写入**

Append these functions:

```python
def ocr_block_to_record(block: OcrBlock) -> dict[str, object]:
    record = asdict(block)
    record["bounds"] = block.bounds
    record["center_x"] = block.center_x
    record["center_y"] = block.center_y
    return record


def _write_per_screen_ocr_text(output_dir: Path, blocks: Iterable[OcrBlock]) -> None:
    by_group: dict[str, list[OcrBlock]] = {}
    for block in blocks:
        by_group.setdefault(block.sample_group, []).append(block)
    for sample_group, group_blocks in by_group.items():
        text_path = output_dir / "screens" / sample_group / "ocr.txt"
        text_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [block.text for block in _ordered_blocks(group_blocks)]
        text_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def write_ocr_outputs(
    *,
    output_dir: Path,
    ocr_blocks: Iterable[OcrBlock],
    detail_rows: Iterable[dict[str, str]],
    metadata: dict[str, object],
) -> OcrOutputPaths:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    blocks = list(ocr_blocks)
    rows = list(detail_rows)

    blocks_csv = output_dir / "ocr_text_by_screenshot.csv"
    detail_csv = output_dir / "taobao_detail_top_raw_ocr.csv"
    metadata_json = output_dir / "metadata.json"

    with blocks_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OCR_BLOCK_COLUMNS)
        writer.writeheader()
        for block in blocks:
            record = ocr_block_to_record(block)
            writer.writerow({column: record.get(column, "") for column in OCR_BLOCK_COLUMNS})

    with detail_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=DETAIL_TOP_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in DETAIL_TOP_COLUMNS})

    _write_per_screen_ocr_text(output_dir, blocks)
    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return OcrOutputPaths(blocks_csv=blocks_csv, detail_csv=detail_csv, metadata_json=metadata_json)
```

- [ ] **Step 4: 运行测试，确认通过**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py::test_write_outputs_creates_blocks_detail_rows_ocr_text_and_metadata -v
```

Expected:

```text
1 passed
```

- [ ] **Step 5: 运行核心测试文件**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr.py -v
```

Expected:

```text
4 passed
```

- [ ] **Step 6: 提交 Task 4**

Run:

```powershell
git add scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py tests/taobao/test_detail_top_ocr.py
git commit -m "feat: write taobao detail OCR outputs"
```

Expected: commit succeeds.

---

### Task 5: 创建 CLI 并支持真实 session 跑批

**Files:**
- Create: `scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py`
- Create: `tests/taobao/test_detail_top_ocr_cli.py`

- [ ] **Step 1: 写 CLI 测试，覆盖默认输出目录和 mock OCR 跑批**

Create `tests/taobao/test_detail_top_ocr_cli.py`:

```python
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.detail_top_ocr_cli_module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_manifest(session_root: Path) -> None:
    session_root.mkdir(parents=True)
    with (session_root / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "session_id": "20260423_taobao_search_filtered_recapture",
            },
            handle,
            ensure_ascii=False,
        )
    with (session_root / "screenshot_manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "sample_group",
                "page_type",
                "capture_index",
                "file_name",
                "relative_path",
                "brand_slug",
                "brand_name",
                "platform",
                "capture_method",
                "source_batch",
                "notes",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "sample_group": "01",
                "page_type": "detail",
                "capture_index": "01",
                "file_name": "01_detail_01.jpg",
                "relative_path": "screenshots/01_detail_01.jpg",
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "platform": "taobao",
                "capture_method": "manual_screenshot",
                "source_batch": "20260423_taobao_search_filtered_recapture",
                "notes": "",
            }
        )
    screenshots = session_root / "screenshots"
    screenshots.mkdir()
    (screenshots / "01_detail_01.jpg").write_bytes(b"fake-jpg")


def test_default_output_dir_sits_under_manual_screenshots_ocr(tmp_path: Path):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"

    assert module.default_output_dir(session_root) == (
        tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture"
    )


def test_run_extraction_writes_outputs_from_mocked_ocr(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"
    write_manifest(session_root)

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    monkeypatch.setattr(
        module,
        "run_ocr_image",
        lambda engine, image_path: [
            [[[20, 875], [80, 875], [80, 910], [20, 910]], "天猫", 0.99],
            [[[20, 920], [220, 920], [220, 970], [20, 970]], "券后￥28.47", 0.99],
            [[[20, 990], [710, 990], [710, 1060], [20, 1060]], "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97],
            [[[20, 1430], [210, 1430], [210, 1470], [20, 1470]], "1斤 特级去皮...", 0.94],
            [[[610, 1430], [710, 1430], [710, 1470], [610, 1470]], "共5款", 0.94],
            [[[20, 1650], [260, 1650], [260, 1690], [20, 1690]], "绿参食品专营店", 0.96],
            [[[280, 1650], [430, 1650], [430, 1690], [280, 1690]], "36.8万粉丝", 0.96],
            [[[20, 1710], [210, 1710], [210, 1750], [20, 1750]], "宝贝质量 4.6 中", 0.96],
            [[[20, 1780], [220, 1780], [220, 1820], [20, 1820]], "评价·6000+", 0.99],
        ],
    )

    written = module.run_extraction(
        SimpleNamespace(
            session_root=session_root,
            output_dir=None,
            min_confidence=0.5,
            max_images=None,
            overwrite=False,
        )
    )

    detail_rows = list(csv.DictReader(written.detail_csv.open(encoding="utf-8-sig")))
    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))

    assert detail_rows[0]["raw_price_text"] == "券后￥28.47"
    assert detail_rows[0]["raw_shop_platform_badge"] == "天猫"
    assert detail_rows[0]["raw_title"] == "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头"
    assert detail_rows[0]["raw_sku_options_text"] == "1斤 特级去皮..."
    assert detail_rows[0]["raw_sku_option_count_text"] == "共5款"
    assert detail_rows[0]["raw_shop_name"] == "绿参食品专营店"
    assert detail_rows[0]["raw_shop_fans_text"] == "36.8万粉丝"
    assert detail_rows[0]["raw_shop_product_quality_text"] == "宝贝质量 4.6 中"
    assert "评价·6000+" not in detail_rows[0]["top_source_text"]
    assert len(block_rows) == 9
    assert metadata["detail_image_count"] == 1
```

- [ ] **Step 2: 运行 CLI 测试，确认失败是脚本不存在**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr_cli.py -v
```

Expected:

```text
FileNotFoundError
```

- [ ] **Step 3: 创建 CLI 脚本**

Create `scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py`:

```python
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import importlib
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


core = importlib.import_module("scripts.taobao.05_extract_detail_top_from_screenshots_ocr_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract Taobao detail top fields from manual screenshots via OCR.")
    parser.add_argument("--session-root", type=Path, required=True, help="Manual screenshot source session directory")
    parser.add_argument("--output-dir", type=Path, default=None, help="OCR output directory")
    parser.add_argument("--min-confidence", type=float, default=0.5, help="Minimum OCR confidence to keep")
    parser.add_argument("--max-images", type=int, default=None, help="Limit detail images for a quick probe")
    parser.add_argument("--overwrite", action="store_true", help="Allow writing into an existing output directory")
    return parser.parse_args(argv)


def default_output_dir(session_root: Path) -> Path:
    session_root = Path(session_root)
    manual_root = session_root.parents[2]
    return manual_root / "02_ocr" / "detail_top" / session_root.name


def create_ocr_engine():
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ModuleNotFoundError as exc:
        raise SystemExit("OCR dependency is missing. Run: uv sync") from exc
    return RapidOCR()


def run_ocr_image(engine: object, image_path: Path):
    result, _ = engine(str(image_path))
    return result or []


def capture_time_text() -> str:
    try:
        tz = ZoneInfo("Asia/Shanghai")
    except Exception:
        tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_extraction(args: argparse.Namespace):
    session_root = Path(args.session_root)
    output_dir = Path(args.output_dir) if args.output_dir is not None else default_output_dir(session_root)
    if output_dir.exists() and not args.overwrite:
        raise FileExistsError(f"Target OCR output directory already exists: {output_dir}")

    source_metadata = read_json(session_root / "metadata.json")
    source_session_id = str(source_metadata.get("session_id") or session_root.name)
    records = core.read_detail_manifest_records(session_root / "screenshot_manifest.csv")
    if args.max_images is not None:
        records = records[: int(args.max_images)]

    engine = create_ocr_engine()
    all_blocks: list[object] = []
    detail_rows: list[dict[str, str]] = []
    for record in records:
        image_path = session_root / record.relative_path
        ocr_result = run_ocr_image(engine, image_path)
        blocks = core.ocr_result_to_blocks(
            source_session_id=source_session_id,
            sample_group=record.sample_group,
            page_type=record.page_type,
            capture_index=record.capture_index,
            screenshot_path=record.relative_path,
            ocr_result=ocr_result,
            min_confidence=float(args.min_confidence),
        )
        ocr_path = f"screens/{record.sample_group}/ocr.txt"
        detail_rows.append(core.extract_detail_top_record(record, blocks, ocr_path=ocr_path))
        all_blocks.extend(blocks)
        print(f"detail {record.sample_group}: ocr_blocks={len(blocks)}")

    return core.write_ocr_outputs(
        output_dir=output_dir,
        ocr_blocks=all_blocks,
        detail_rows=detail_rows,
        metadata={
            "source_session_id": source_session_id,
            "source_session_root": str(session_root),
            "brand_slug": str(source_metadata.get("brand_slug", "")),
            "brand_name": str(source_metadata.get("brand_name", "")),
            "platform": "taobao",
            "stage_name": "manual_screenshot_detail_top_ocr",
            "ocr_engine": "rapidocr_onnxruntime",
            "min_confidence": float(args.min_confidence),
            "detail_image_count": len(records),
            "ocr_block_count": len(all_blocks),
            "detail_row_count": len(detail_rows),
            "parser_version": core.PARSER_VERSION,
            "created_at": capture_time_text(),
            "notes": "Full detail screenshots are OCRed for audit, but field extraction only uses top product information before review/detail content.",
        },
    )


def main(argv: list[str] | None = None) -> None:
    written = run_extraction(parse_args(argv))
    print(f"Taobao detail top OCR complete: detail={written.detail_csv} blocks={written.blocks_csv}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行 CLI 测试，确认通过**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao/test_detail_top_ocr_cli.py -v
```

Expected:

```text
2 passed
```

- [ ] **Step 5: 运行淘宝测试集**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao -v
```

Expected: existing Taobao tests plus new tests pass. If the total count differs from the current repo, the command must still finish with zero failures.

- [ ] **Step 6: 提交 Task 5**

Run:

```powershell
git add scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py tests/taobao/test_detail_top_ocr_cli.py
git commit -m "feat: add taobao detail OCR CLI"
```

Expected: commit succeeds.

---

### Task 6: 对真实 2026-04-23 批次跑 OCR 输出

**Files:**
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/metadata.json`
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/ocr_text_by_screenshot.csv`
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv`
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/screens/*/ocr.txt`

- [ ] **Step 1: 用 3 张图试跑**

Run:

```powershell
.\.venv\Scripts\python.exe scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py `
  --session-root data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture `
  --output-dir data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture_probe `
  --max-images 3
```

Expected:

```text
detail 01: ocr_blocks=
detail 02: ocr_blocks=
detail 03: ocr_blocks=
Taobao detail top OCR complete:
```

- [ ] **Step 2: 查看试跑 CSV 前几行**

Run:

```powershell
Get-Content -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\02_ocr\detail_top\20260423_taobao_search_filtered_recapture_probe\taobao_detail_top_raw_ocr.csv' -TotalCount 5
```

Expected:

```text
brand_slug,brand_name,platform,source_session_id,sample_group,screenshot_file,screenshot_path,ocr_path,raw_title,raw_shop_platform_badge,raw_price_text
```

The first three data rows should have non-empty `sample_group`, `screenshot_file`, `top_source_text`, and usually non-empty `raw_price_text`.

- [ ] **Step 3: 删除试跑输出**

Run:

```powershell
Remove-Item -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\02_ocr\detail_top\20260423_taobao_search_filtered_recapture_probe' -Recurse -Force
```

Expected: command exits with code `0`.

- [ ] **Step 4: 跑完整 40 张 detail 图**

Run:

```powershell
.\.venv\Scripts\python.exe scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py `
  --session-root data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture
```

Expected:

```text
detail 01: ocr_blocks=
detail 02: ocr_blocks=
detail 03 through detail 39: ocr_blocks=
detail 40: ocr_blocks=
Taobao detail top OCR complete:
```

Expected runtime based on the 2026-04-23 local benchmark: about 3 minutes for 40 detail screenshots.

- [ ] **Step 5: 验证输出行数**

Run:

```powershell
$out = 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\02_ocr\detail_top\20260423_taobao_search_filtered_recapture'
$detailRows = @(Import-Csv -LiteralPath "$out\taobao_detail_top_raw_ocr.csv")
$blockRows = @(Import-Csv -LiteralPath "$out\ocr_text_by_screenshot.csv")
$metadata = Get-Content -LiteralPath "$out\metadata.json" -Raw | ConvertFrom-Json
[pscustomobject]@{
  DetailRows = $detailRows.Count
  BlockRows = $blockRows.Count
  MetadataDetailCount = $metadata.detail_image_count
  MetadataRowCount = $metadata.detail_row_count
}
```

Expected:

```text
DetailRows           : 40
BlockRows            : greater than 0
MetadataDetailCount  : 40
MetadataRowCount     : 40
```

- [ ] **Step 6: 抽查字段缺失提示**

Run:

```powershell
$out = 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\02_ocr\detail_top\20260423_taobao_search_filtered_recapture'
Import-Csv -LiteralPath "$out\taobao_detail_top_raw_ocr.csv" |
  Select-Object sample_group,raw_shop_platform_badge,raw_title,raw_price_text,raw_sku_option_count_text,raw_shop_name,raw_shop_fans_text,raw_shop_product_quality_text,notes |
  Format-Table -AutoSize
```

Expected: every row has `sample_group`; rows with missing title, price, or shop contain explicit `notes`. `raw_shop_platform_badge`, `raw_sku_option_count_text`, and shop score fields may be empty when OCR cannot see those page elements.

- [ ] **Step 7: 提交真实 OCR 输出**

Run:

```powershell
git add data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture
git commit -m "data: add zhangqiu taobao detail OCR outputs"
```

Expected: commit succeeds. The committed data should be CSV, JSON, and small OCR text files, not source JPG screenshots.

---

### Task 7: 全量验证和收尾

**Files:**
- Read: `tests/taobao/`
- Read: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/`

- [ ] **Step 1: 跑 Taobao 测试集**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/taobao -v
```

Expected: command exits with code `0`.

- [ ] **Step 2: 跑项目测试集**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests -v
```

Expected: command exits with code `0`.

- [ ] **Step 3: 查看 OCR 输出目录结构**

Run:

```powershell
Get-ChildItem -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\02_ocr\detail_top\20260423_taobao_search_filtered_recapture' -Recurse |
  Select-Object FullName,Length |
  Format-Table -AutoSize
```

Expected: includes `metadata.json`, `ocr_text_by_screenshot.csv`, `taobao_detail_top_raw_ocr.csv`, and `screens/<sample_group>/ocr.txt`.

- [ ] **Step 4: 查看工作区只包含本任务相关新增项和既有未跟踪项**

Run:

```powershell
git status --short
```

Expected: this OCR feature's committed files are clean. Existing unrelated local files may still appear, including Tengzhou Pinduoduo data, logs, studies, `.vscode/`, and the legacy script directory if it has not been committed separately.

- [ ] **Step 5: 汇报结果**

Report:

```text
完成了详情页顶部主信息 OCR 第一版：新增 CLI、核心规则、测试和 2026-04-23 批次输出。验证命令：.\.venv\Scripts\python.exe -m pytest tests -v。真实批次输出 40 行详情页字段，OCR 文本块数以 metadata.json 为准。
```

---

## 自查

- Spec coverage: 覆盖了用户选择的方案 1，也明确第一版只做顶部主信息，不处理评价区、问大家、店铺推荐和长图宣传文案。
- Data separation: 输出放在 `manual_screenshots/02_ocr/detail_top/`，不写入既有 Taobao listings/comments，也不改 master 表。
- Test coverage: 核心 OCR block、manifest detail 过滤、顶部字段规则、输出写入、CLI mock 跑批都有测试。
- Performance: 使用整图 OCR，不做裁剪优化；本地基准约 3 分钟处理 40 张 detail 图。
- Placeholder scan: 本计划没有保留未决占位项或未绑定到具体文件/命令的步骤。
