# Zhangqiu Taobao Comment OCR Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a first-pass OCR pipeline that reads the 2026-04-23 Zhangqiu Taobao manual comment screenshots, extracts each currently visible valid comment into one row, links every comment back to its paired detail screenshot, and writes reviewable CSV outputs.

**Architecture:** Reuse the existing manual screenshot session as the immutable source. Run RapidOCR on full `*_comment_01.jpg` images, persist all OCR blocks for audit, then apply conservative layout and text rules to group blocks into comment candidates. Keep the OCR output separate from existing Taobao listing/comment tables because this screenshot batch is a new independent sample. Use `source_session_id + sample_group` to backfill `detail_title_text` and `detail_shop_name` from the existing detail-top OCR output.

**Tech Stack:** Python 3.11, `rapidocr_onnxruntime`, standard-library `csv` and `json`, pytest.

---

## 文件结构

- Create: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`
  - 职责：纯函数核心。把 RapidOCR 结果转换成文本块、读取截图 manifest、读取 detail-top OCR 回填映射、归组评论候选、抽取评论字段、写 CSV 和 metadata。
- Create: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
  - 职责：命令行入口。读取已有 session，创建 OCR 引擎，逐张处理 `comment` 截图，调用 core 写结果。
- Create: `tests/taobao/test_comment_ocr.py`
  - 职责：测试核心规则，不跑真实 OCR，使用手写 OCR blocks 覆盖评论切分、字段抽取、排除分类、详情页回填和输出写入。
- Create: `tests/taobao/test_comment_ocr_cli.py`
  - 职责：测试 CLI 默认输出目录、manifest 过滤、OCR 引擎 mock、detail-top OCR 回填、`max_images` 限制。
- Input dependency: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv`
  - 职责：作为评论表 `detail_title_text` 和 `detail_shop_name` 的回填来源。
- Output directory: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/`
  - 职责：保存这批评论页 OCR 派生数据。
- Output file: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/ocr_text_by_screenshot.csv`
  - 职责：保存所有 comment 截图的整图 OCR 文本块，便于人工复核。
- Output file: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/taobao_comment_raw_ocr.csv`
  - 职责：保存每条当前可见有效评论的一行结构化记录。
- Output file: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/taobao_comment_exclusion_sample.csv`
  - 职责：保存被排除的无效候选或噪声文本，保留审计证据。
- Output file: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/metadata.json`
  - 职责：保存 OCR 引擎、源 session、阈值、图片数量、评论数量、排除数量、字段版本等元数据。
- Output files: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/screens/<sample_group>/ocr.txt`
  - 职责：每张 comment 截图的 OCR 原文，便于打开单独看。
- Do not modify: `data/master/brands_master.csv`
- Do not modify: `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`
- Do not modify: `data/brands/zhangqiu_dacong/pipelines/taobao/comments/`
- Do not modify: existing detail-top OCR outputs under `manual_screenshots/02_ocr/detail_top/`

## 输出字段

`ocr_text_by_screenshot.csv` columns:

```text
source_session_id,sample_group,page_type,capture_index,block_index,text,confidence,bounds,left,top,right,bottom,center_x,center_y,screenshot_path
```

`taobao_comment_raw_ocr.csv` columns:

```text
brand_slug,brand_name,platform,source_session_id,sample_group,comment_screenshot_file,detail_screenshot_file,screenshot_path,ocr_path,comment_id,comment_index,detail_title_text,detail_shop_name,raw_rating_text,raw_comment_text,raw_user_text,raw_user_vip_text,raw_user_level_text,raw_purchase_quantity_text,raw_comment_time_text,raw_sku_text,raw_repurchase_text,raw_comment_tag_text,raw_image_marker_text,raw_followup_text,raw_followup_time_text,raw_like_count_text,raw_seller_reply_text,raw_extra_metadata_text,comment_source_text,has_88vip,has_image,has_followup,has_seller_reply,is_repurchase,like_count_value,parse_confidence,is_truncated,truncation_position,layout_warning,parser_version,notes
```

`taobao_comment_exclusion_sample.csv` columns:

```text
brand_slug,brand_name,platform,source_session_id,sample_group,comment_screenshot_file,screenshot_path,candidate_index,excluded_text,exclude_reason,source_text,parser_version,notes
```

字段与规则要求：

- 评论表和详情表的关联键必须是 `source_session_id + sample_group`。
- 评论表唯一键使用 `comment_id`，其值应为确定性字符串，例如 `zhangqiu_dacong_taobao_comment_01_0001`。
- `detail_screenshot_file` 应按样本组回填为 `<sample_group>_detail_01.jpg`。
- 只复制 `detail_title_text` 和 `detail_shop_name`，不复制价格。
- `like_count_value` 只有在 `raw_like_count_text` 能无歧义解析为整数时才填写。
- `parse_confidence` 允许值：`high`、`medium`、`low`。
- `truncation_position` 允许值：`none`、`top`、`bottom`。
- `layout_warning` 允许为空，或使用 `possible_stitch_gap`、`large_vertical_gap`、`top_cutoff`、`bottom_cutoff`。
- 排除原因至少包含：`default_positive_review`、`too_short_generic`、`navigation_or_filter_text`、`shop_or_product_noise`、`duplicate_stitch_fragment`、`truncated_without_body`、`no_comment_body`。

---

### Task 1: 创建核心数据结构、manifest 过滤和 detail-top 关联读取

**Files:**
- Create: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`
- Test: `tests/taobao/test_comment_ocr.py`

- [ ] **Step 1: 写失败测试，覆盖 OCR 结果到 block 的转换**

Create `tests/taobao/test_comment_ocr.py` with this first test:

```python
from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path


def load_core_module():
    return importlib.import_module("scripts.taobao.06_extract_comments_from_screenshots_ocr_core")


def test_ocr_result_to_blocks_filters_confidence_and_normalizes_geometry():
    core = load_core_module()

    blocks = core.ocr_result_to_blocks(
        source_session_id="20260423_taobao_search_filtered_recapture",
        sample_group="01",
        page_type="comment",
        capture_index="01",
        screenshot_path="screenshots/01_comment_01.jpg",
        ocr_result=[
            [[[20.1, 120.2], [180.7, 120.0], [180.5, 156.1], [20.0, 156.0]], "  超赞  ", 0.99],
            [[[1, 1], [10, 1], [10, 10], [1, 10]], "低置信", 0.10],
        ],
        min_confidence=0.5,
    )

    assert len(blocks) == 1
    assert blocks[0].source_session_id == "20260423_taobao_search_filtered_recapture"
    assert blocks[0].sample_group == "01"
    assert blocks[0].page_type == "comment"
    assert blocks[0].capture_index == "01"
    assert blocks[0].block_index == 1
    assert blocks[0].text == "超赞"
    assert blocks[0].bounds == "[20,120][181,156]"
    assert blocks[0].center_x == 100.5
    assert blocks[0].center_y == 138.0
```

- [ ] **Step 2: 运行单测，确认失败是模块不存在**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py::test_ocr_result_to_blocks_filters_confidence_and_normalizes_geometry -v
```

Expected:

```text
ModuleNotFoundError: No module named 'scripts.taobao.06_extract_comments_from_screenshots_ocr_core'
```

- [ ] **Step 3: 在 core 中建立常量、dataclass 和 OCR block 规范化**

Create `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py` with these initial definitions:

```python
from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Iterable


PARSER_VERSION = "taobao_comment_ocr_v1"
PLATFORM = "taobao"
COMMENT_PAGE_TYPE = "comment"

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

COMMENT_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "comment_screenshot_file",
    "detail_screenshot_file",
    "screenshot_path",
    "ocr_path",
    "comment_id",
    "comment_index",
    "detail_title_text",
    "detail_shop_name",
    "raw_rating_text",
    "raw_comment_text",
    "raw_user_text",
    "raw_user_vip_text",
    "raw_user_level_text",
    "raw_purchase_quantity_text",
    "raw_comment_time_text",
    "raw_sku_text",
    "raw_repurchase_text",
    "raw_comment_tag_text",
    "raw_image_marker_text",
    "raw_followup_text",
    "raw_followup_time_text",
    "raw_like_count_text",
    "raw_seller_reply_text",
    "raw_extra_metadata_text",
    "comment_source_text",
    "has_88vip",
    "has_image",
    "has_followup",
    "has_seller_reply",
    "is_repurchase",
    "like_count_value",
    "parse_confidence",
    "is_truncated",
    "truncation_position",
    "layout_warning",
    "parser_version",
    "notes",
]

EXCLUSION_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "comment_screenshot_file",
    "screenshot_path",
    "candidate_index",
    "excluded_text",
    "exclude_reason",
    "source_text",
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
        clean = clean_text(text)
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

- [ ] **Step 4: 添加 manifest 过滤和 detail-top 回填读取测试**

Append these tests to `tests/taobao/test_comment_ocr.py`:

```python
def test_read_comment_manifest_records_keeps_only_comment_rows(tmp_path: Path):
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

    records = core.read_comment_manifest_records(manifest)

    assert len(records) == 1
    assert records[0].page_type == "comment"
    assert records[0].file_name == "01_comment_01.jpg"


def test_read_detail_lookup_maps_title_and_shop_by_session_and_sample_group(tmp_path: Path):
    core = load_core_module()
    detail_csv = tmp_path / "taobao_detail_top_raw_ocr.csv"
    with detail_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "source_session_id",
                "sample_group",
                "screenshot_file",
                "raw_title",
                "raw_shop_name",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "source_session_id": "20260423_taobao_search_filtered_recapture",
                "sample_group": "01",
                "screenshot_file": "01_detail_01.jpg",
                "raw_title": "山东章丘大葱新鲜特级现挖",
                "raw_shop_name": "绿参食品专营店",
            }
        )

    detail_lookup = core.read_detail_lookup(detail_csv)

    assert detail_lookup[("20260423_taobao_search_filtered_recapture", "01")] == {
        "detail_screenshot_file": "01_detail_01.jpg",
        "detail_title_text": "山东章丘大葱新鲜特级现挖",
        "detail_shop_name": "绿参食品专营店",
    }
```

- [ ] **Step 5: 实现 comment manifest 过滤和 detail lookup 读取**

Add these functions to `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`:

```python
def read_comment_manifest_records(manifest_path: Path) -> list[ScreenshotManifestRecord]:
    manifest_path = Path(manifest_path)
    records: list[ScreenshotManifestRecord] = []
    with manifest_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if clean_text(row.get("page_type", "")).lower() != COMMENT_PAGE_TYPE:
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


def read_detail_lookup(detail_csv_path: Path) -> dict[tuple[str, str], dict[str, str]]:
    lookup: dict[tuple[str, str], dict[str, str]] = {}
    with Path(detail_csv_path).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (clean_text(row["source_session_id"]), clean_text(row["sample_group"]))
            lookup[key] = {
                "detail_screenshot_file": clean_text(row.get("screenshot_file", "")),
                "detail_title_text": clean_text(row.get("raw_title", "")),
                "detail_shop_name": clean_text(row.get("raw_shop_name", "")),
            }
    return lookup
```

- [ ] **Step 6: 运行当前测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py -v
```

Expected:

```text
3 passed
```

---

### Task 2: 设计评论候选归组、排除规则和字段抽取的测试夹具

**Files:**
- Update: `tests/taobao/test_comment_ocr.py`

- [ ] **Step 1: 先写一组完整评论测试，覆盖字段抽取和详情页回填**

Append this test:

```python
def test_extract_comment_rows_parses_visible_comment_fields_and_detail_backfill():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 1, "超赞", 0.99, 24, 120, 90, 152, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 2, "青禾***", 0.98, 24, 170, 138, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 3, "88VIP", 0.97, 150, 170, 214, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 4, "L4", 0.97, 224, 170, 260, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 5, "葱很新鲜, 甜脆, 分量足。", 0.98, 24, 230, 548, 312, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 6, "2026-04-23 规格:5斤装", 0.97, 24, 332, 320, 366, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 7, "买了2件", 0.97, 338, 332, 416, 366, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 8, "回购第2次", 0.96, 430, 332, 520, 366, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 9, "有图片", 0.96, 24, 388, 90, 420, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 10, "点赞 12", 0.96, 420, 388, 500, 420, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 11, "商家回复: 感谢支持", 0.96, 24, 442, 280, 510, "screenshots/01_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="comment",
        capture_index="01",
        file_name="01_comment_01.jpg",
        relative_path="screenshots/01_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    detail_lookup = {
        ("20260423_taobao_search_filtered_recapture", "01"): {
            "detail_screenshot_file": "01_detail_01.jpg",
            "detail_title_text": "山东章丘大葱新鲜特级现挖",
            "detail_shop_name": "绿参食品专营店",
        }
    }

    result = core.extract_comment_rows(record, blocks, detail_lookup=detail_lookup, ocr_path="screens/01/ocr.txt")

    assert len(result.comment_rows) == 1
    row = result.comment_rows[0]
    assert row["detail_screenshot_file"] == "01_detail_01.jpg"
    assert row["detail_title_text"] == "山东章丘大葱新鲜特级现挖"
    assert row["detail_shop_name"] == "绿参食品专营店"
    assert row["raw_rating_text"] == "超赞"
    assert row["raw_user_text"] == "青禾***"
    assert row["raw_user_vip_text"] == "88VIP"
    assert row["raw_user_level_text"] == "L4"
    assert row["raw_comment_text"] == "葱很新鲜, 甜脆, 分量足。"
    assert row["raw_comment_time_text"] == "2026-04-23"
    assert row["raw_sku_text"] == "规格:5斤装"
    assert row["raw_purchase_quantity_text"] == "买了2件"
    assert row["raw_repurchase_text"] == "回购第2次"
    assert row["raw_image_marker_text"] == "有图片"
    assert row["raw_like_count_text"] == "点赞 12"
    assert row["raw_seller_reply_text"] == "商家回复: 感谢支持"
    assert row["has_88vip"] == "1"
    assert row["has_image"] == "1"
    assert row["has_seller_reply"] == "1"
    assert row["is_repurchase"] == "1"
    assert row["like_count_value"] == "12"
    assert row["parse_confidence"] == "high"
    assert row["is_truncated"] == "0"
    assert row["truncation_position"] == "none"
    assert row["layout_warning"] == ""
    assert row["notes"] == ""
    assert result.exclusion_rows == []
```

- [ ] **Step 2: 再写排除测试，覆盖默认好评和页面噪声**

Append this test:

```python
def test_extract_comment_rows_excludes_default_positive_and_navigation_noise():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "02", "comment", "01", 1, "全部评价", 0.99, 18, 80, 120, 112, "screenshots/02_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "02", "comment", "01", 2, "有图", 0.99, 132, 80, 180, 112, "screenshots/02_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "02", "comment", "01", 3, "此用户没有填写评价", 0.99, 24, 210, 280, 244, "screenshots/02_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="02",
        page_type="comment",
        capture_index="01",
        file_name="02_comment_01.jpg",
        relative_path="screenshots/02_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/02/ocr.txt")

    assert result.comment_rows == []
    assert [row["exclude_reason"] for row in result.exclusion_rows] == [
        "navigation_or_filter_text",
        "navigation_or_filter_text",
        "default_positive_review",
    ]
```

- [ ] **Step 3: 写低置信裁切测试，覆盖顶部和底部截断标记**

Append this test:

```python
def test_extract_comment_rows_marks_bottom_truncated_comment_as_low_confidence():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "03", "comment", "01", 1, "普通用户", 0.98, 24, 1680, 128, 1712, "screenshots/03_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "03", "comment", "01", 2, "葱很嫩, 但是最后一行没截全", 0.98, 24, 1740, 420, 1810, "screenshots/03_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="03",
        page_type="comment",
        capture_index="01",
        file_name="03_comment_01.jpg",
        relative_path="screenshots/03_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/03/ocr.txt")

    assert len(result.comment_rows) == 1
    row = result.comment_rows[0]
    assert row["raw_comment_text"] == "葱很嫩, 但是最后一行没截全"
    assert row["parse_confidence"] == "low"
    assert row["is_truncated"] == "1"
    assert row["truncation_position"] == "bottom"
    assert row["layout_warning"] == "bottom_cutoff"
```

- [ ] **Step 4: 运行测试，确认现在失败在缺少抽取逻辑**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py -v
```

Expected failures should point to missing `extract_comment_rows` or mismatched extracted fields.

---

### Task 3: 实现评论候选归组、排除分类和字段抽取

**Files:**
- Update: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 在 core 中建立候选结果 dataclass 和基础正则**

Add these definitions:

```python
from dataclasses import asdict, dataclass, field


RATING_MARKERS = ("超赞", "一般", "糟糕")
VIP_MARKERS = ("88VIP",)
FOLLOWUP_MARKERS = ("追评",)
SELLER_REPLY_MARKERS = ("商家回复", "卖家回复")
IMAGE_MARKERS = ("有图片", "共1张", "共2张", "共3张", "晒图")
NAVIGATION_MARKERS = ("全部评价", "有图", "最新", "好评", "差评", "筛选", "排序")
DEFAULT_REVIEW_MARKERS = ("此用户没有填写评价", "系统默认好评")
REPURCHASE_MARKERS = ("回购", "第2次", "第3次", "再次购买")
LIKE_RE = re.compile(r"(?:点赞|赞)\s*(\d+)")
DATE_RE = re.compile(r"(20\d{2}[-./]\d{1,2}[-./]\d{1,2})")
QUANTITY_RE = re.compile(r"(买了\d+[件盒斤袋包个])")
SKU_RE = re.compile(r"(规格[:：].+)")


@dataclass(frozen=True, slots=True)
class CommentExtractionResult:
    comment_rows: list[dict[str, str]]
    exclusion_rows: list[dict[str, str]]


@dataclass(frozen=True, slots=True)
class CommentCandidate:
    candidate_index: int
    blocks: list[OcrBlock]
    layout_warning: str = ""
    is_truncated: bool = False
    truncation_position: str = "none"
```

- [ ] **Step 2: 先写最小实现，让测试能通过**

Implement these helpers and `extract_comment_rows()`:

```python
def _ordered_blocks(blocks: Iterable[OcrBlock]) -> list[OcrBlock]:
    return sorted(list(blocks), key=lambda item: (item.top, item.left, item.block_index))


def _join_unique_texts(texts: Iterable[str]) -> str:
    seen: set[str] = set()
    parts: list[str] = []
    for text in texts:
        clean = clean_text(text)
        if clean and clean not in seen:
            parts.append(clean)
            seen.add(clean)
    return " | ".join(parts)


def _is_navigation_text(text: str) -> bool:
    return any(marker in text for marker in NAVIGATION_MARKERS)


def _is_default_positive_text(text: str) -> bool:
    return any(marker in text for marker in DEFAULT_REVIEW_MARKERS)


def _candidate_groups(blocks: list[OcrBlock]) -> list[CommentCandidate]:
    ordered = _ordered_blocks(blocks)
    groups: list[list[OcrBlock]] = []
    current: list[OcrBlock] = []
    last_top = None
    for block in ordered:
        if _is_navigation_text(block.text):
            groups.append([block])
            current = []
            last_top = None
            continue
        if last_top is None or (block.top - last_top) <= 120:
            current.append(block)
        else:
            if current:
                groups.append(current)
            current = [block]
        last_top = block.top
    if current:
        groups.append(current)

    candidates: list[CommentCandidate] = []
    for index, group in enumerate(groups, start=1):
        top = min(block.top for block in group)
        bottom = max(block.bottom for block in group)
        warning = ""
        truncated = False
        position = "none"
        if top <= 120:
            truncated = True
            position = "top"
            warning = "top_cutoff"
        if bottom >= 1780:
            truncated = True
            position = "bottom"
            warning = "bottom_cutoff"
        candidates.append(
            CommentCandidate(
                candidate_index=index,
                blocks=group,
                layout_warning=warning,
                is_truncated=truncated,
                truncation_position=position,
            )
        )
    return candidates


def _detail_fields(detail_lookup: dict[tuple[str, str], dict[str, str]], source_session_id: str, sample_group: str) -> dict[str, str]:
    return detail_lookup.get(
        (source_session_id, sample_group),
        {
            "detail_screenshot_file": f"{sample_group}_detail_01.jpg",
            "detail_title_text": "",
            "detail_shop_name": "",
        },
    )


def _parse_comment_candidate(
    record: ScreenshotManifestRecord,
    source_session_id: str,
    candidate: CommentCandidate,
    detail_fields: dict[str, str],
    ocr_path: str,
) -> tuple[dict[str, str] | None, dict[str, str] | None]:
    texts = [block.text for block in _ordered_blocks(candidate.blocks)]
    source_text = _join_unique_texts(texts)
    if not texts:
        return None, None
    if all(_is_navigation_text(text) for text in texts):
        return None, {
            "brand_slug": record.brand_slug,
            "brand_name": record.brand_name,
            "platform": record.platform,
            "source_session_id": source_session_id,
            "sample_group": record.sample_group,
            "comment_screenshot_file": record.file_name,
            "screenshot_path": record.relative_path,
            "candidate_index": str(candidate.candidate_index),
            "excluded_text": source_text,
            "exclude_reason": "navigation_or_filter_text",
            "source_text": source_text,
            "parser_version": PARSER_VERSION,
            "notes": "",
        }
    if any(_is_default_positive_text(text) for text in texts):
        return None, {
            "brand_slug": record.brand_slug,
            "brand_name": record.brand_name,
            "platform": record.platform,
            "source_session_id": source_session_id,
            "sample_group": record.sample_group,
            "comment_screenshot_file": record.file_name,
            "screenshot_path": record.relative_path,
            "candidate_index": str(candidate.candidate_index),
            "excluded_text": source_text,
            "exclude_reason": "default_positive_review",
            "source_text": source_text,
            "parser_version": PARSER_VERSION,
            "notes": "",
        }

    rating_text = next((text for text in texts if text in RATING_MARKERS), "")
    user_text = next((text for text in texts if "***" in text or "用户" in text), "")
    vip_text = next((text for text in texts if any(marker in text for marker in VIP_MARKERS)), "")
    level_text = next((text for text in texts if re.fullmatch(r"[LV]\d+", text)), "")
    comment_text = next(
        (
            text
            for text in texts
            if len(text) >= 8
            and text not in (rating_text, user_text, vip_text, level_text)
            and not DATE_RE.search(text)
            and not text.startswith("商家回复")
        ),
        "",
    )
    meta_text = next((text for text in texts if DATE_RE.search(text)), "")
    date_match = DATE_RE.search(meta_text)
    sku_match = SKU_RE.search(meta_text)
    quantity_text = next((text for text in texts if QUANTITY_RE.search(text)), "")
    repurchase_text = next((text for text in texts if any(marker in text for marker in REPURCHASE_MARKERS)), "")
    image_text = next((text for text in texts if any(marker in text for marker in IMAGE_MARKERS)), "")
    followup_text = next((text for text in texts if text.startswith("追评")), "")
    seller_reply_text = next((text for text in texts if any(marker in text for marker in SELLER_REPLY_MARKERS)), "")
    like_text = next((text for text in texts if LIKE_RE.search(text)), "")
    like_match = LIKE_RE.search(like_text)

    if not comment_text:
        exclude_reason = "truncated_without_body" if candidate.is_truncated else "no_comment_body"
        return None, {
            "brand_slug": record.brand_slug,
            "brand_name": record.brand_name,
            "platform": record.platform,
            "source_session_id": source_session_id,
            "sample_group": record.sample_group,
            "comment_screenshot_file": record.file_name,
            "screenshot_path": record.relative_path,
            "candidate_index": str(candidate.candidate_index),
            "excluded_text": source_text,
            "exclude_reason": exclude_reason,
            "source_text": source_text,
            "parser_version": PARSER_VERSION,
            "notes": "",
        }

    notes: list[str] = []
    confidence = "high"
    if not (user_text or date_match or sku_match):
        confidence = "medium"
        notes.append("missing_comment_metadata")
    if candidate.is_truncated:
        confidence = "low"
        notes.append(f"{candidate.truncation_position}_truncated")

    row = {
        "brand_slug": record.brand_slug,
        "brand_name": record.brand_name,
        "platform": record.platform,
        "source_session_id": source_session_id,
        "sample_group": record.sample_group,
        "comment_screenshot_file": record.file_name,
        "detail_screenshot_file": detail_fields["detail_screenshot_file"],
        "screenshot_path": record.relative_path,
        "ocr_path": ocr_path,
        "comment_id": "",
        "comment_index": "",
        "detail_title_text": detail_fields["detail_title_text"],
        "detail_shop_name": detail_fields["detail_shop_name"],
        "raw_rating_text": rating_text,
        "raw_comment_text": comment_text,
        "raw_user_text": user_text,
        "raw_user_vip_text": vip_text,
        "raw_user_level_text": level_text,
        "raw_purchase_quantity_text": quantity_text,
        "raw_comment_time_text": clean_text(date_match.group(1)) if date_match else "",
        "raw_sku_text": clean_text(sku_match.group(1)) if sku_match else "",
        "raw_repurchase_text": repurchase_text,
        "raw_comment_tag_text": "",
        "raw_image_marker_text": image_text,
        "raw_followup_text": followup_text,
        "raw_followup_time_text": "",
        "raw_like_count_text": like_text,
        "raw_seller_reply_text": seller_reply_text,
        "raw_extra_metadata_text": "",
        "comment_source_text": source_text,
        "has_88vip": "1" if vip_text else "0",
        "has_image": "1" if image_text else "0",
        "has_followup": "1" if followup_text else "0",
        "has_seller_reply": "1" if seller_reply_text else "0",
        "is_repurchase": "1" if repurchase_text else "0",
        "like_count_value": like_match.group(1) if like_match else "",
        "parse_confidence": confidence,
        "is_truncated": "1" if candidate.is_truncated else "0",
        "truncation_position": candidate.truncation_position,
        "layout_warning": candidate.layout_warning,
        "parser_version": PARSER_VERSION,
        "notes": ";".join(notes),
    }
    return row, None


def extract_comment_rows(
    record: ScreenshotManifestRecord,
    blocks: list[OcrBlock],
    *,
    detail_lookup: dict[tuple[str, str], dict[str, str]],
    ocr_path: str,
) -> CommentExtractionResult:
    source_session_id = record.source_batch
    detail_fields = _detail_fields(detail_lookup, source_session_id, record.sample_group)
    comment_rows: list[dict[str, str]] = []
    exclusion_rows: list[dict[str, str]] = []
    for candidate in _candidate_groups(blocks):
        row, exclusion = _parse_comment_candidate(record, source_session_id, candidate, detail_fields, ocr_path)
        if row is not None:
            comment_rows.append(row)
        if exclusion is not None:
            exclusion_rows.append(exclusion)
    for index, row in enumerate(comment_rows, start=1):
        row["comment_index"] = str(index)
        row["comment_id"] = f"{record.brand_slug}_{record.platform}_comment_{record.sample_group}_{index:04d}"
    return CommentExtractionResult(comment_rows=comment_rows, exclusion_rows=exclusion_rows)
```

- [ ] **Step 3: 跑测试并修正实现，直到全部通过**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py -v
```

Expected:

```text
6 passed
```

---

### Task 4: 补强字段规则，覆盖追评、模板短评排除和拼接间距标记

**Files:**
- Update: `tests/taobao/test_comment_ocr.py`
- Update: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 写追评与商家回复共存测试**

Append this test:

```python
def test_extract_comment_rows_keeps_followup_and_followup_time():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 1, "回头客***", 0.98, 24, 180, 140, 214, "screenshots/04_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 2, "第一次买就很满意。", 0.98, 24, 236, 360, 302, "screenshots/04_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 3, "2026-04-20 规格:3斤装", 0.98, 24, 320, 260, 354, "screenshots/04_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 4, "追评 2026-04-24 又买了一次, 还是很脆", 0.98, 24, 420, 520, 490, "screenshots/04_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="04",
        page_type="comment",
        capture_index="01",
        file_name="04_comment_01.jpg",
        relative_path="screenshots/04_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/04/ocr.txt")

    row = result.comment_rows[0]
    assert row["raw_followup_text"] == "追评 2026-04-24 又买了一次, 还是很脆"
    assert row["raw_followup_time_text"] == "2026-04-24"
    assert row["has_followup"] == "1"
```

- [ ] **Step 2: 写无效短评和大间距拼接风险测试**

Append this test:

```python
def test_extract_comment_rows_excludes_generic_short_comment_and_marks_large_gap():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 1, "买家***", 0.98, 24, 180, 140, 214, "screenshots/05_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 2, "不错", 0.98, 24, 238, 88, 270, "screenshots/05_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 3, "普通用户", 0.98, 24, 740, 128, 774, "screenshots/05_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 4, "葱挺嫩, 物流也快。", 0.98, 24, 805, 320, 872, "screenshots/05_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="05",
        page_type="comment",
        capture_index="01",
        file_name="05_comment_01.jpg",
        relative_path="screenshots/05_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/05/ocr.txt")

    assert len(result.comment_rows) == 1
    assert result.comment_rows[0]["layout_warning"] == "large_vertical_gap"
    assert result.exclusion_rows[0]["exclude_reason"] == "too_short_generic"
```

- [ ] **Step 3: 扩展 core 规则**

Update core logic:

```python
GENERIC_SHORT_REVIEW_MARKERS = ("好", "很好", "不错", "满意")


def _is_generic_short_review(text: str) -> bool:
    return clean_text(text) in GENERIC_SHORT_REVIEW_MARKERS


def _candidate_groups(blocks: list[OcrBlock]) -> list[CommentCandidate]:
    ordered = _ordered_blocks(blocks)
    grouped: list[tuple[list[OcrBlock], str]] = []
    current: list[OcrBlock] = []
    pending_warning = ""
    last_bottom = None
    for block in ordered:
        if _is_navigation_text(block.text):
            grouped.append(([block], ""))
            current = []
            last_bottom = None
            pending_warning = ""
            continue
        if not current:
            current = [block]
        else:
            vertical_gap = block.top - int(last_bottom or current[-1].bottom)
            if vertical_gap > 240:
                grouped.append((current, pending_warning))
                current = [block]
                pending_warning = "large_vertical_gap"
            elif vertical_gap > 120:
                grouped.append((current, pending_warning))
                current = [block]
                pending_warning = "possible_stitch_gap"
            else:
                current.append(block)
        last_bottom = block.bottom
    if current:
        grouped.append((current, pending_warning))

    candidates: list[CommentCandidate] = []
    for index, (group, pending_warning) in enumerate(grouped, start=1):
        top = min(block.top for block in group)
        bottom = max(block.bottom for block in group)
        warning = pending_warning
        truncated = False
        position = "none"
        if top <= 120:
            truncated = True
            position = "top"
            warning = warning or "top_cutoff"
        if bottom >= 1780:
            truncated = True
            position = "bottom"
            warning = warning or "bottom_cutoff"
        candidates.append(
            CommentCandidate(
                candidate_index=index,
                blocks=group,
                layout_warning=warning,
                is_truncated=truncated,
                truncation_position=position,
            )
        )
    return candidates


def _build_exclusion_row(
    record: ScreenshotManifestRecord,
    source_session_id: str,
    candidate_index: int,
    source_text: str,
    exclude_reason: str,
    notes: str = "",
) -> dict[str, str]:
    return {
        "brand_slug": record.brand_slug,
        "brand_name": record.brand_name,
        "platform": record.platform,
        "source_session_id": source_session_id,
        "sample_group": record.sample_group,
        "comment_screenshot_file": record.file_name,
        "screenshot_path": record.relative_path,
        "candidate_index": str(candidate_index),
        "excluded_text": source_text,
        "exclude_reason": exclude_reason,
        "source_text": source_text,
        "parser_version": PARSER_VERSION,
        "notes": notes,
    }


def _parse_comment_candidate(
    record: ScreenshotManifestRecord,
    source_session_id: str,
    candidate: CommentCandidate,
    detail_fields: dict[str, str],
    ocr_path: str,
) -> tuple[dict[str, str] | None, dict[str, str] | None]:
    texts = [block.text for block in _ordered_blocks(candidate.blocks)]
    source_text = _join_unique_texts(texts)
    if not texts:
        return None, None
    if all(_is_navigation_text(text) for text in texts):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "navigation_or_filter_text",
        )
    if any(_is_default_positive_text(text) for text in texts):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "default_positive_review",
        )

    rating_text = next((text for text in texts if text in RATING_MARKERS), "")
    user_text = next((text for text in texts if "***" in text or "用户" in text), "")
    vip_text = next((text for text in texts if any(marker in text for marker in VIP_MARKERS)), "")
    level_text = next((text for text in texts if re.fullmatch(r"[LV]\\d+", text)), "")
    comment_text = next(
        (
            text
            for text in texts
            if len(text) >= 2
            and text not in (rating_text, user_text, vip_text, level_text)
            and not DATE_RE.search(text)
            and not text.startswith("商家回复")
            and not text.startswith("追评")
            and not QUANTITY_RE.search(text)
            and not LIKE_RE.search(text)
        ),
        "",
    )
    meta_text = next((text for text in texts if DATE_RE.search(text)), "")
    date_match = DATE_RE.search(meta_text)
    sku_match = SKU_RE.search(meta_text)
    quantity_text = next((text for text in texts if QUANTITY_RE.search(text)), "")
    repurchase_text = next((text for text in texts if any(marker in text for marker in REPURCHASE_MARKERS)), "")
    image_text = next((text for text in texts if any(marker in text for marker in IMAGE_MARKERS)), "")
    followup_text = next((text for text in texts if text.startswith("追评")), "")
    followup_time_match = DATE_RE.search(followup_text)
    seller_reply_text = next((text for text in texts if any(marker in text for marker in SELLER_REPLY_MARKERS)), "")
    like_text = next((text for text in texts if LIKE_RE.search(text)), "")
    like_match = LIKE_RE.search(like_text)

    if not comment_text:
        exclude_reason = "truncated_without_body" if candidate.is_truncated else "no_comment_body"
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            exclude_reason,
        )
    if _is_generic_short_review(comment_text) and not (date_match or sku_match or seller_reply_text or followup_text):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "too_short_generic",
        )

    notes: list[str] = []
    confidence = "high"
    if not (user_text or date_match or sku_match):
        confidence = "medium"
        notes.append("missing_comment_metadata")
    if candidate.is_truncated:
        confidence = "low"
        notes.append(f"{candidate.truncation_position}_truncated")

    row = {
        "brand_slug": record.brand_slug,
        "brand_name": record.brand_name,
        "platform": record.platform,
        "source_session_id": source_session_id,
        "sample_group": record.sample_group,
        "comment_screenshot_file": record.file_name,
        "detail_screenshot_file": detail_fields["detail_screenshot_file"],
        "screenshot_path": record.relative_path,
        "ocr_path": ocr_path,
        "comment_id": "",
        "comment_index": "",
        "detail_title_text": detail_fields["detail_title_text"],
        "detail_shop_name": detail_fields["detail_shop_name"],
        "raw_rating_text": rating_text,
        "raw_comment_text": comment_text,
        "raw_user_text": user_text,
        "raw_user_vip_text": vip_text,
        "raw_user_level_text": level_text,
        "raw_purchase_quantity_text": quantity_text,
        "raw_comment_time_text": clean_text(date_match.group(1)) if date_match else "",
        "raw_sku_text": clean_text(sku_match.group(1)) if sku_match else "",
        "raw_repurchase_text": repurchase_text,
        "raw_comment_tag_text": "",
        "raw_image_marker_text": image_text,
        "raw_followup_text": followup_text,
        "raw_followup_time_text": clean_text(followup_time_match.group(1)) if followup_time_match else "",
        "raw_like_count_text": like_text,
        "raw_seller_reply_text": seller_reply_text,
        "raw_extra_metadata_text": "",
        "comment_source_text": source_text,
        "has_88vip": "1" if vip_text else "0",
        "has_image": "1" if image_text else "0",
        "has_followup": "1" if followup_text else "0",
        "has_seller_reply": "1" if seller_reply_text else "0",
        "is_repurchase": "1" if repurchase_text else "0",
        "like_count_value": like_match.group(1) if like_match else "",
        "parse_confidence": confidence,
        "is_truncated": "1" if candidate.is_truncated else "0",
        "truncation_position": candidate.truncation_position,
        "layout_warning": candidate.layout_warning,
        "parser_version": PARSER_VERSION,
        "notes": ";".join(notes),
    }
    return row, None
```

- [ ] **Step 4: 运行测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py -v
```

Expected:

```text
8 passed
```

---

### Task 5: 实现输出写入、OCR 文本落盘和 metadata

**Files:**
- Update: `tests/taobao/test_comment_ocr.py`
- Update: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 写输出测试，覆盖三张表、ocr.txt 和 metadata**

Append this test:

```python
def test_write_outputs_creates_blocks_comment_rows_exclusions_ocr_text_and_metadata(tmp_path: Path):
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 1, "超赞", 0.99, 24, 120, 90, 152, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 2, "青禾***", 0.98, 24, 170, 138, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 3, "葱很新鲜, 甜脆, 分量足。", 0.98, 24, 230, 548, 312, "screenshots/01_comment_01.jpg"),
    ]
    comment_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "comment_screenshot_file": "01_comment_01.jpg",
            "detail_screenshot_file": "01_detail_01.jpg",
            "screenshot_path": "screenshots/01_comment_01.jpg",
            "ocr_path": "screens/01/ocr.txt",
            "comment_id": "zhangqiu_dacong_taobao_comment_01_0001",
            "comment_index": "1",
            "detail_title_text": "山东章丘大葱新鲜特级现挖",
            "detail_shop_name": "绿参食品专营店",
            "raw_rating_text": "超赞",
            "raw_comment_text": "葱很新鲜, 甜脆, 分量足。",
            "raw_user_text": "青禾***",
            "raw_user_vip_text": "",
            "raw_user_level_text": "",
            "raw_purchase_quantity_text": "",
            "raw_comment_time_text": "",
            "raw_sku_text": "",
            "raw_repurchase_text": "",
            "raw_comment_tag_text": "",
            "raw_image_marker_text": "",
            "raw_followup_text": "",
            "raw_followup_time_text": "",
            "raw_like_count_text": "",
            "raw_seller_reply_text": "",
            "raw_extra_metadata_text": "",
            "comment_source_text": "超赞 | 青禾*** | 葱很新鲜, 甜脆, 分量足。",
            "has_88vip": "0",
            "has_image": "0",
            "has_followup": "0",
            "has_seller_reply": "0",
            "is_repurchase": "0",
            "like_count_value": "",
            "parse_confidence": "medium",
            "is_truncated": "0",
            "truncation_position": "none",
            "layout_warning": "",
            "parser_version": "taobao_comment_ocr_v1",
            "notes": "missing_comment_metadata",
        }
    ]
    exclusion_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "comment_screenshot_file": "01_comment_01.jpg",
            "screenshot_path": "screenshots/01_comment_01.jpg",
            "candidate_index": "2",
            "excluded_text": "此用户没有填写评价",
            "exclude_reason": "default_positive_review",
            "source_text": "此用户没有填写评价",
            "parser_version": "taobao_comment_ocr_v1",
            "notes": "",
        }
    ]

    written = core.write_ocr_outputs(
        output_dir=tmp_path / "comments" / "20260423_taobao_search_filtered_recapture",
        ocr_blocks=blocks,
        comment_rows=comment_rows,
        exclusion_rows=exclusion_rows,
        metadata={
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "ocr_engine": "rapidocr_onnxruntime",
            "comment_image_count": 1,
            "comment_row_count": 1,
            "exclusion_row_count": 1,
        },
    )

    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    comment_csv_rows = list(csv.DictReader(written.comment_csv.open(encoding="utf-8-sig")))
    exclusion_csv_rows = list(csv.DictReader(written.exclusion_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))
    ocr_text = (written.comment_csv.parent / "screens" / "01" / "ocr.txt").read_text(encoding="utf-8")

    assert block_rows[0]["text"] == "超赞"
    assert comment_csv_rows[0]["detail_shop_name"] == "绿参食品专营店"
    assert comment_csv_rows[0]["raw_comment_text"] == "葱很新鲜, 甜脆, 分量足。"
    assert exclusion_csv_rows[0]["exclude_reason"] == "default_positive_review"
    assert metadata["comment_row_count"] == 1
    assert "青禾***" in ocr_text
```

- [ ] **Step 2: 实现输出路径 dataclass 和写盘函数**

Add this implementation:

```python
@dataclass(frozen=True, slots=True)
class OcrOutputPaths:
    blocks_csv: Path
    comment_csv: Path
    exclusion_csv: Path
    metadata_json: Path


def _write_csv(path: Path, fieldnames: list[str], rows: Iterable[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _write_ocr_text_files(output_dir: Path, ocr_blocks: list[OcrBlock]) -> None:
    grouped: dict[str, list[OcrBlock]] = {}
    for block in _ordered_blocks(ocr_blocks):
        grouped.setdefault(block.sample_group, []).append(block)
    for sample_group, blocks in grouped.items():
        text = "\n".join(block.text for block in _ordered_blocks(blocks))
        path = output_dir / "screens" / sample_group / "ocr.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def write_ocr_outputs(
    *,
    output_dir: Path,
    ocr_blocks: list[OcrBlock],
    comment_rows: list[dict[str, str]],
    exclusion_rows: list[dict[str, str]],
    metadata: dict[str, object],
) -> OcrOutputPaths:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    blocks_csv = output_dir / "ocr_text_by_screenshot.csv"
    comment_csv = output_dir / "taobao_comment_raw_ocr.csv"
    exclusion_csv = output_dir / "taobao_comment_exclusion_sample.csv"
    metadata_json = output_dir / "metadata.json"

    _write_csv(
        blocks_csv,
        OCR_BLOCK_COLUMNS,
        [
            {
                **asdict(block),
                "bounds": block.bounds,
                "center_x": block.center_x,
                "center_y": block.center_y,
            }
            for block in _ordered_blocks(ocr_blocks)
        ],
    )
    _write_csv(comment_csv, COMMENT_COLUMNS, comment_rows)
    _write_csv(exclusion_csv, EXCLUSION_COLUMNS, exclusion_rows)
    _write_ocr_text_files(output_dir, ocr_blocks)
    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return OcrOutputPaths(
        blocks_csv=blocks_csv,
        comment_csv=comment_csv,
        exclusion_csv=exclusion_csv,
        metadata_json=metadata_json,
    )
```

- [ ] **Step 3: 运行测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py -v
```

Expected:

```text
9 passed
```

---

### Task 6: 创建 CLI，串起 session、detail-top 输出和真实 OCR

**Files:**
- Create: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
- Create: `tests/taobao/test_comment_ocr_cli.py`

- [ ] **Step 1: 先写 CLI 测试**

Create `tests/taobao/test_comment_ocr_cli.py`:

```python
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/06_extract_comments_from_screenshots_ocr.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.comment_ocr_cli_module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_session(session_root: Path) -> None:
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
    screenshots = session_root / "screenshots"
    screenshots.mkdir()
    (screenshots / "01_comment_01.jpg").write_bytes(b"fake-jpg")


def write_detail_csv(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["source_session_id", "sample_group", "screenshot_file", "raw_title", "raw_shop_name"],
        )
        writer.writeheader()
        writer.writerow(
            {
                "source_session_id": "20260423_taobao_search_filtered_recapture",
                "sample_group": "01",
                "screenshot_file": "01_detail_01.jpg",
                "raw_title": "山东章丘大葱新鲜特级现挖",
                "raw_shop_name": "绿参食品专营店",
            }
        )


def test_default_output_dir_sits_under_manual_screenshots_ocr(tmp_path: Path):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"

    assert module.default_output_dir(session_root) == (
        tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture"
    )


def test_default_detail_csv_path_points_to_detail_top_output(tmp_path: Path):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"

    assert module.default_detail_csv_path(session_root) == (
        tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv"
    )


def test_run_extraction_writes_outputs_from_mocked_ocr(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"
    write_session(session_root)
    write_detail_csv(module.default_detail_csv_path(session_root))

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    monkeypatch.setattr(
        module,
        "run_ocr_image",
        lambda engine, image_path: [
            [[[24, 120], [90, 120], [90, 152], [24, 152]], "超赞", 0.99],
            [[[24, 170], [138, 170], [138, 205], [24, 205]], "青禾***", 0.98],
            [[[150, 170], [214, 170], [214, 205], [150, 205]], "88VIP", 0.97],
            [[[24, 230], [548, 230], [548, 312], [24, 312]], "葱很新鲜, 甜脆, 分量足。", 0.98],
            [[[24, 332], [320, 332], [320, 366], [24, 366]], "2026-04-23 规格:5斤装", 0.97],
        ],
    )

    written = module.run_extraction(
        SimpleNamespace(
            session_root=session_root,
            output_dir=None,
            detail_csv=None,
            min_confidence=0.5,
            max_images=None,
            overwrite=False,
        )
    )

    comment_rows = list(csv.DictReader(written.comment_csv.open(encoding="utf-8-sig")))
    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))

    assert comment_rows[0]["detail_title_text"] == "山东章丘大葱新鲜特级现挖"
    assert comment_rows[0]["detail_shop_name"] == "绿参食品专营店"
    assert comment_rows[0]["raw_comment_text"] == "葱很新鲜, 甜脆, 分量足。"
    assert comment_rows[0]["raw_rating_text"] == "超赞"
    assert comment_rows[0]["has_88vip"] == "1"
    assert len(block_rows) == 5
    assert metadata["comment_image_count"] == 1
    assert metadata["comment_row_count"] == 1
```

- [ ] **Step 2: 运行测试，确认 CLI 模块不存在**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr_cli.py -v
```

Expected:

```text
FileNotFoundError: /Users/gary_freeman/Documents/Projects/Shandong_Agricultural_Product_Brands/scripts/taobao/06_extract_comments_from_screenshots_ocr.py
```

- [ ] **Step 3: 创建 CLI 模块**

Create `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`:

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


core = importlib.import_module("scripts.taobao.06_extract_comments_from_screenshots_ocr_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract Taobao comment fields from manual screenshots via OCR.")
    parser.add_argument("--session-root", type=Path, required=True, help="Manual screenshot source session directory")
    parser.add_argument("--output-dir", type=Path, default=None, help="OCR output directory")
    parser.add_argument("--detail-csv", type=Path, default=None, help="Detail top OCR CSV used for title/shop backfill")
    parser.add_argument("--min-confidence", type=float, default=0.5, help="Minimum OCR confidence to keep")
    parser.add_argument("--max-images", type=int, default=None, help="Limit comment images for a quick probe")
    parser.add_argument("--overwrite", action="store_true", help="Allow writing into an existing output directory")
    return parser.parse_args(argv)


def default_output_dir(session_root: Path) -> Path:
    session_root = Path(session_root)
    manual_root = session_root.parents[2]
    return manual_root / "02_ocr" / "comments" / session_root.name


def default_detail_csv_path(session_root: Path) -> Path:
    session_root = Path(session_root)
    manual_root = session_root.parents[2]
    return manual_root / "02_ocr" / "detail_top" / session_root.name / "taobao_detail_top_raw_ocr.csv"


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

    detail_csv = Path(args.detail_csv) if args.detail_csv is not None else default_detail_csv_path(session_root)
    if not detail_csv.exists():
        raise FileNotFoundError(f"Detail top OCR CSV not found: {detail_csv}")

    source_metadata = read_json(session_root / "metadata.json")
    source_session_id = str(source_metadata.get("session_id") or session_root.name)
    records = core.read_comment_manifest_records(session_root / "screenshot_manifest.csv")
    if args.max_images is not None:
        records = records[: int(args.max_images)]

    detail_lookup = core.read_detail_lookup(detail_csv)
    engine = create_ocr_engine()
    all_blocks: list[object] = []
    comment_rows: list[dict[str, str]] = []
    exclusion_rows: list[dict[str, str]] = []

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
        extracted = core.extract_comment_rows(record, blocks, detail_lookup=detail_lookup, ocr_path=ocr_path)
        all_blocks.extend(blocks)
        comment_rows.extend(extracted.comment_rows)
        exclusion_rows.extend(extracted.exclusion_rows)
        print(
            f"comment {record.sample_group}: ocr_blocks={len(blocks)} "
            f"comments={len(extracted.comment_rows)} exclusions={len(extracted.exclusion_rows)}"
        )

    return core.write_ocr_outputs(
        output_dir=output_dir,
        ocr_blocks=all_blocks,
        comment_rows=comment_rows,
        exclusion_rows=exclusion_rows,
        metadata={
            "source_session_id": source_session_id,
            "source_session_root": str(session_root),
            "detail_csv_path": str(detail_csv),
            "brand_slug": str(source_metadata.get("brand_slug", "")),
            "brand_name": str(source_metadata.get("brand_name", "")),
            "platform": "taobao",
            "stage_name": "manual_screenshot_comment_ocr",
            "ocr_engine": "rapidocr_onnxruntime",
            "min_confidence": float(args.min_confidence),
            "comment_image_count": len(records),
            "ocr_block_count": len(all_blocks),
            "comment_row_count": len(comment_rows),
            "exclusion_row_count": len(exclusion_rows),
            "parser_version": core.PARSER_VERSION,
            "created_at": capture_time_text(),
            "notes": "Each output row represents one visible valid comment candidate from a manual screenshot. Detail title and shop name are backfilled from detail-top OCR output by source_session_id + sample_group.",
        },
    )


def main(argv: list[str] | None = None) -> None:
    written = run_extraction(parse_args(argv))
    print(f"Taobao comment OCR complete: comments={written.comment_csv} blocks={written.blocks_csv}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 运行 CLI 测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr_cli.py -v
```

Expected:

```text
3 passed
```

---

### Task 7: 跑完整测试集合并做小批量探测运行

**Files:**
- Update if needed: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`
- Update if needed: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
- Update if needed: `tests/taobao/test_comment_ocr.py`
- Update if needed: `tests/taobao/test_comment_ocr_cli.py`

- [ ] **Step 1: 运行评论页相关测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py tests/taobao/test_comment_ocr_cli.py -v
```

Expected:

```text
12 passed
```

- [ ] **Step 2: 运行 taobao 测试子集，确认没有破坏既有行为**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao -v
```

Expected: existing taobao suite plus the two new files should all pass.

- [ ] **Step 3: 用真实 session 做 3 张图片的小批量探测**

Run:

```bash
./.venv/bin/python scripts/taobao/06_extract_comments_from_screenshots_ocr.py \
  --session-root data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture \
  --max-images 3
```

Expected:

- 命令打印 3 组 `comment <sample_group>` 处理日志。
- 生成目录 `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/`
- 写出 `ocr_text_by_screenshot.csv`、`taobao_comment_raw_ocr.csv`、`taobao_comment_exclusion_sample.csv`、`metadata.json`
- `metadata.json` 中 `comment_image_count == 3`

- [ ] **Step 4: 抽查输出，确认字段和排除规则符合预期**

Run:

```bash
./.venv/bin/python - <<'PY'
import csv, json
from pathlib import Path
base = Path("data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture")
with (base / "taobao_comment_raw_ocr.csv").open(encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.DictReader(handle))
print("comment_rows", len(rows))
print("first_comment_keys", list(rows[0].keys())[:12] if rows else [])
print("first_comment", {k: rows[0][k] for k in ["sample_group", "detail_title_text", "detail_shop_name", "raw_comment_text", "parse_confidence"]} if rows else {})
with (base / "taobao_comment_exclusion_sample.csv").open(encoding="utf-8-sig", newline="") as handle:
    exclusions = list(csv.DictReader(handle))
print("exclusion_rows", len(exclusions))
print("first_exclusion", {k: exclusions[0][k] for k in ["sample_group", "exclude_reason", "excluded_text"]} if exclusions else {})
print("metadata", json.loads((base / "metadata.json").read_text(encoding="utf-8"))["comment_image_count"])
PY
```

Expected:

- 主表至少出现一条 `raw_comment_text` 非空记录。
- 详情页回填字段非空。
- exclusion 表中应能看到默认好评或 UI 噪声类原因。

If the probe output looks wrong, adjust extraction rules and re-run this task before continuing.

---

### Task 8: 对完整 40 张评论截图跑真实 OCR 并验证结果

**Files:**
- Output only under `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/`

- [ ] **Step 1: 删除 probe 输出目录，避免全量运行受旧文件干扰**

Run:

```bash
rm -rf data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture
```

Expected: output directory removed.

- [ ] **Step 2: 跑完整 OCR**

Run:

```bash
./.venv/bin/python scripts/taobao/06_extract_comments_from_screenshots_ocr.py \
  --session-root data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture
```

Expected:

- 命令处理全部 40 张 `comment` 截图。
- 输出目录重建完成。
- `metadata.json` 中 `comment_image_count == 40`

- [ ] **Step 3: 统计输出规模**

Run:

```bash
./.venv/bin/python - <<'PY'
import csv, json
from pathlib import Path
base = Path("data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture")
def count_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return sum(1 for _ in csv.DictReader(handle))
metadata = json.loads((base / "metadata.json").read_text(encoding="utf-8"))
print("comment_rows", count_rows(base / "taobao_comment_raw_ocr.csv"))
print("exclusion_rows", count_rows(base / "taobao_comment_exclusion_sample.csv"))
print("ocr_blocks", count_rows(base / "ocr_text_by_screenshot.csv"))
print("comment_image_count", metadata["comment_image_count"])
PY
```

Expected:

- `comment_image_count` 为 `40`
- `comment_rows` 大于 `0`
- `ocr_blocks` 明显大于 `comment_rows`

- [ ] **Step 4: 手工 spot-check 至少 3 个样本组**

Run:

```bash
./.venv/bin/python - <<'PY'
import csv
from pathlib import Path
base = Path("data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture")
with (base / "taobao_comment_raw_ocr.csv").open(encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.DictReader(handle))
for sample_group in ["01", "10", "20"]:
    sample_rows = [row for row in rows if row["sample_group"] == sample_group][:2]
    print("sample_group", sample_group, "rows", len(sample_rows))
    for row in sample_rows:
        print({
            "comment_id": row["comment_id"],
            "detail_title_text": row["detail_title_text"],
            "raw_user_text": row["raw_user_text"],
            "raw_comment_text": row["raw_comment_text"],
            "parse_confidence": row["parse_confidence"],
            "is_truncated": row["is_truncated"],
            "layout_warning": row["layout_warning"],
        })
PY
```

Expected:

- 至少能看到 3 个样本组的真实评论。
- `detail_title_text` 和 `detail_shop_name` 已经从 detail-top OCR 成功回填。
- 若存在裁切记录，应看到 `parse_confidence=low` 与相应截断标记。

---

### Task 9: 最终验证、文档检查和收尾

**Files:**
- Review: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`
- Review: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
- Review: `tests/taobao/test_comment_ocr.py`
- Review: `tests/taobao/test_comment_ocr_cli.py`
- Review: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/metadata.json`

- [ ] **Step 1: 运行全量测试**

Run:

```bash
./.venv/bin/python -m pytest tests -v
```

Expected: all repo tests pass.

- [ ] **Step 2: 做计划自检**

Verify manually:

- 新增脚本文件名与计划一致，均位于 `scripts/taobao/06_*`
- 测试文件名与计划一致，均位于 `tests/taobao/`
- 评论表字段、排除表字段、join key 与 spec 完全一致
- 只复制 `detail_title_text`、`detail_shop_name`，未复制价格
- 排除原因包含已确认的 7 类
- 裁切和低置信规则已落地
- `metadata.json` 中记录了 detail CSV 路径和 parser 版本

- [ ] **Step 3: 汇总结果，准备进入 branch 完成流程**

Report:

- 新增/修改文件清单
- 测试命令及通过情况
- 真实 OCR 输出规模
- 任何仍需人工复核的低置信风险，例如长截图拼接和底部裁切

At this point implementation is complete and ready for `finishing-a-development-branch`.
