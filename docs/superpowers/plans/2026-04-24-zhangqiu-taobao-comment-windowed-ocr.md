# Zhangqiu Taobao Comment Windowed OCR Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:subagent-driven-development` (recommended) or `superpowers:executing-plans` to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the current full-image Taobao comment OCR flow with a windowed OCR pipeline that slices each long comment screenshot into overlapping vertical windows, OCRs each window separately, deduplicates overlap repeats, and writes one final comment-level CSV plus full audit evidence.

**Architecture:** Reuse the existing `06_extract_comments_from_screenshots_ocr` command entrypoint, but change the data flow from `full image -> OCR -> extract` to `full image -> window slices -> per-window OCR -> per-window extract -> cross-window dedupe -> final outputs`. Keep detail-top backfill via `source_session_id + sample_group`, and preserve all intermediate evidence by saving window images, per-window OCR text, OCR blocks, exclusion rows, and dedupe audit rows.

**Tech Stack:** Python 3.11, Pillow, `rapidocr_onnxruntime`, standard-library `csv` and `json`, pytest.

---

## 文件结构

- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`
  - 职责：新增长图切窗、窗口 metadata、窗口级 OCR block 标准化、窗口级评论抽取、跨窗口去重、去重审计写出。
- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
  - 职责：改成先切窗，再逐窗 OCR，再汇总去重。
- Modify: `tests/taobao/test_comment_ocr.py`
  - 职责：新增切窗测试、窗口字段测试、去重测试、窗口 OCR 输出测试。
- Modify: `tests/taobao/test_comment_ocr_cli.py`
  - 职责：新增窗口输出路径测试、窗口 OCR 汇总测试、dedupe audit 测试。
- Output directory: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/`
  - 新增：
    - `windows/<sample_group>/<window>.jpg`
    - `screens/<sample_group>/<window>.ocr.txt`
    - `taobao_comment_dedupe_audit.csv`
- Do not modify: `data/master/brands_master.csv`
- Do not modify: `data/brands/zhangqiu_dacong/pipelines/taobao/comments/`
- Do not modify: `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`
- Dependency only: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv`

## 输出字段

`ocr_text_by_screenshot.csv` columns:

```text
source_session_id,sample_group,page_type,capture_index,source_comment_image,window_id,window_index,window_top,window_bottom,block_index,text,confidence,bounds,left,top,right,bottom,center_x,center_y,screenshot_path
```

`taobao_comment_raw_ocr.csv` columns:

```text
brand_slug,brand_name,platform,source_session_id,sample_group,comment_screenshot_file,detail_screenshot_file,screenshot_path,ocr_path,source_comment_image,window_id,window_index,window_top,window_bottom,comment_id,comment_index,detail_title_text,detail_shop_name,raw_rating_text,raw_comment_text,raw_user_text,raw_user_vip_text,raw_user_level_text,raw_purchase_quantity_text,raw_comment_time_text,raw_sku_text,raw_repurchase_text,raw_comment_tag_text,raw_image_marker_text,raw_followup_text,raw_followup_time_text,raw_like_count_text,raw_seller_reply_text,raw_extra_metadata_text,comment_source_text,dedupe_key,has_88vip,has_image,has_followup,has_seller_reply,is_repurchase,like_count_value,parse_confidence,is_truncated,truncation_position,layout_warning,parser_version,notes
```

`taobao_comment_exclusion_sample.csv` columns:

```text
brand_slug,brand_name,platform,source_session_id,sample_group,comment_screenshot_file,screenshot_path,source_comment_image,window_id,window_index,window_top,window_bottom,candidate_index,excluded_text,exclude_reason,source_text,parser_version,notes
```

`taobao_comment_dedupe_audit.csv` columns:

```text
sample_group,kept_comment_id,dropped_window_id,dropped_comment_source_text,dedupe_key,dedupe_reason
```

窗口参数固定为：

```text
window_height=2400
step=1600
overlap=800
```

---

### Task 1: 增加长图切窗数据结构与裁切逻辑

**Files:**
- Modify: `tests/taobao/test_comment_ocr.py`
- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 先写切窗失败测试**

Append these tests to `tests/taobao/test_comment_ocr.py`:

```python
def test_build_comment_windows_creates_overlapping_vertical_slices():
    core = load_core_module()

    windows = core.build_comment_windows(
        sample_group="01",
        comment_file_name="01_comment_01.jpg",
        image_width=1256,
        image_height=5200,
        window_height=2400,
        step=1600,
    )

    assert [window.window_id for window in windows] == [
        "01_comment_01_w01",
        "01_comment_01_w02",
        "01_comment_01_w03",
    ]
    assert [(window.window_top, window.window_bottom) for window in windows] == [
        (0, 2400),
        (1600, 4000),
        (2800, 5200),
    ]


def test_build_comment_windows_returns_single_window_for_short_image():
    core = load_core_module()

    windows = core.build_comment_windows(
        sample_group="02",
        comment_file_name="02_comment_01.jpg",
        image_width=1256,
        image_height=1800,
        window_height=2400,
        step=1600,
    )

    assert len(windows) == 1
    assert windows[0].window_id == "02_comment_01_w01"
    assert windows[0].window_top == 0
    assert windows[0].window_bottom == 1800
```

- [ ] **Step 2: 跑测试，确认失败点是函数未定义**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py::test_build_comment_windows_creates_overlapping_vertical_slices tests/taobao/test_comment_ocr.py::test_build_comment_windows_returns_single_window_for_short_image -v
```

Expected:

```text
AttributeError: module 'scripts.taobao.06_extract_comments_from_screenshots_ocr_core' has no attribute 'build_comment_windows'
```

- [ ] **Step 3: 增加窗口 dataclass 与切窗函数**

Add these definitions to `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py` near the existing dataclasses:

```python
@dataclass(frozen=True, slots=True)
class CommentWindow:
    sample_group: str
    source_comment_image: str
    window_id: str
    window_index: int
    window_top: int
    window_bottom: int
    image_width: int
    image_height: int

    @property
    def file_name(self) -> str:
        return f"{self.window_id}.jpg"


def build_comment_windows(
    *,
    sample_group: str,
    comment_file_name: str,
    image_width: int,
    image_height: int,
    window_height: int,
    step: int,
) -> list[CommentWindow]:
    if window_height <= 0:
        raise ValueError("window_height must be positive")
    if step <= 0:
        raise ValueError("step must be positive")
    if image_height <= window_height:
        return [
            CommentWindow(
                sample_group=sample_group,
                source_comment_image=comment_file_name,
                window_id=f"{Path(comment_file_name).stem}_w01",
                window_index=1,
                window_top=0,
                window_bottom=image_height,
                image_width=image_width,
                image_height=image_height,
            )
        ]

    starts = list(range(0, max(1, image_height - window_height + 1), step))
    last_top = image_height - window_height
    if starts[-1] != last_top:
        starts.append(last_top)

    windows: list[CommentWindow] = []
    for index, top in enumerate(starts, start=1):
        bottom = min(image_height, top + window_height)
        windows.append(
            CommentWindow(
                sample_group=sample_group,
                source_comment_image=comment_file_name,
                window_id=f"{Path(comment_file_name).stem}_w{index:02d}",
                window_index=index,
                window_top=top,
                window_bottom=bottom,
                image_width=image_width,
                image_height=image_height,
            )
        )
    return windows
```

- [ ] **Step 4: 增加实际裁图测试**

Append this test:

```python
def test_write_window_images_crops_expected_regions(tmp_path: Path):
    from PIL import Image

    core = load_core_module()
    source_image = tmp_path / "01_comment_01.jpg"
    Image.new("RGB", (100, 5200), color="white").save(source_image)
    windows = core.build_comment_windows(
        sample_group="01",
        comment_file_name="01_comment_01.jpg",
        image_width=100,
        image_height=5200,
        window_height=2400,
        step=1600,
    )

    written = core.write_window_images(
        source_image_path=source_image,
        output_dir=tmp_path / "windows" / "01",
        windows=windows,
    )

    assert [path.name for path in written] == [
        "01_comment_01_w01.jpg",
        "01_comment_01_w02.jpg",
        "01_comment_01_w03.jpg",
    ]
```

- [ ] **Step 5: 实现窗口图写盘**

Add this implementation:

```python
def write_window_images(
    *,
    source_image_path: Path,
    output_dir: Path,
    windows: list[CommentWindow],
) -> list[Path]:
    from PIL import Image

    source_image_path = Path(source_image_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    with Image.open(source_image_path) as image:
        for window in windows:
            cropped = image.crop((0, window.window_top, image.width, window.window_bottom))
            window_path = output_dir / window.file_name
            cropped.save(window_path)
            written.append(window_path)
    return written
```

- [ ] **Step 6: 运行切窗测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py::test_build_comment_windows_creates_overlapping_vertical_slices tests/taobao/test_comment_ocr.py::test_build_comment_windows_returns_single_window_for_short_image tests/taobao/test_comment_ocr.py::test_write_window_images_crops_expected_regions -v
```

Expected:

```text
3 passed
```

- [ ] **Step 7: Commit**

Run:

```bash
git add tests/taobao/test_comment_ocr.py scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
git commit -m "feat: add taobao comment window slicing"
```

---

### Task 2: 让 OCR blocks 和证据输出感知窗口来源

**Files:**
- Modify: `tests/taobao/test_comment_ocr.py`
- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 先写窗口字段失败测试**

Append this test:

```python
def test_ocr_result_to_blocks_keeps_window_metadata():
    core = load_core_module()

    blocks = core.ocr_result_to_blocks(
        source_session_id="20260423_taobao_search_filtered_recapture",
        sample_group="01",
        page_type="comment",
        capture_index="01",
        source_comment_image="01_comment_01.jpg",
        window_id="01_comment_01_w02",
        window_index=2,
        window_top=1600,
        window_bottom=4000,
        screenshot_path="windows/01/01_comment_01_w02.jpg",
        ocr_result=[
            [[[20, 120], [180, 120], [180, 156], [20, 156]], "超赞", 0.99],
        ],
        min_confidence=0.5,
    )

    assert blocks[0].source_comment_image == "01_comment_01.jpg"
    assert blocks[0].window_id == "01_comment_01_w02"
    assert blocks[0].window_index == 2
    assert blocks[0].window_top == 1600
    assert blocks[0].window_bottom == 4000
    assert blocks[0].screenshot_path == "windows/01/01_comment_01_w02.jpg"
```

- [ ] **Step 2: 扩展 OcrBlock 与 OCR schema**

Update `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`:

```python
OCR_BLOCK_COLUMNS = [
    "source_session_id",
    "sample_group",
    "page_type",
    "capture_index",
    "source_comment_image",
    "window_id",
    "window_index",
    "window_top",
    "window_bottom",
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


@dataclass(frozen=True, slots=True)
class OcrBlock:
    source_session_id: str
    sample_group: str
    page_type: str
    capture_index: str
    source_comment_image: str
    window_id: str
    window_index: int
    window_top: int
    window_bottom: int
    block_index: int
    text: str
    confidence: float
    left: int
    top: int
    right: int
    bottom: int
    screenshot_path: str
```

Update `ocr_result_to_blocks()` signature and row construction:

```python
def ocr_result_to_blocks(
    *,
    source_session_id: str,
    sample_group: str,
    page_type: str,
    capture_index: str,
    source_comment_image: str,
    window_id: str,
    window_index: int,
    window_top: int,
    window_bottom: int,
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
                source_comment_image=source_comment_image,
                window_id=window_id,
                window_index=window_index,
                window_top=window_top,
                window_bottom=window_bottom,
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

- [ ] **Step 3: 为每个窗口写 OCR 原文与聚合 OCR 原文**

Append this test:

```python
def test_write_outputs_writes_window_ocr_text_and_group_aggregate(tmp_path: Path):
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", "01_comment_01.jpg", "01_comment_01_w01", 1, 0, 2400, 1, "超赞", 0.99, 24, 120, 90, 152, "windows/01/01_comment_01_w01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", "01_comment_01.jpg", "01_comment_01_w01", 1, 0, 2400, 2, "很好吃", 0.98, 24, 220, 200, 280, "windows/01/01_comment_01_w01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", "01_comment_01.jpg", "01_comment_01_w02", 2, 1600, 4000, 1, "用户_1", 0.98, 24, 180, 140, 214, "windows/01/01_comment_01_w02.jpg"),
    ]

    written = core.write_ocr_outputs(
        output_dir=tmp_path / "comments" / "20260423_taobao_search_filtered_recapture",
        ocr_blocks=blocks,
        comment_rows=[],
        exclusion_rows=[],
        dedupe_audit_rows=[],
        metadata={"comment_image_count": 1},
    )

    assert (written.comment_csv.parent / "screens" / "01" / "01_comment_01_w01.ocr.txt").exists()
    assert (written.comment_csv.parent / "screens" / "01" / "01_comment_01_w02.ocr.txt").exists()
    aggregate = (written.comment_csv.parent / "screens" / "01" / "ocr.txt").read_text(encoding="utf-8")
    assert "超赞" in aggregate
    assert "用户_1" in aggregate
```

- [ ] **Step 4: 扩展输出路径 dataclass 和写盘函数**

Update `OcrOutputPaths` and `write_ocr_outputs()`:

```python
@dataclass(frozen=True, slots=True)
class OcrOutputPaths:
    blocks_csv: Path
    comment_csv: Path
    exclusion_csv: Path
    dedupe_audit_csv: Path
    metadata_json: Path


def _write_window_ocr_text_files(output_dir: Path, ocr_blocks: list[OcrBlock]) -> None:
    grouped_by_sample: dict[str, dict[str, list[OcrBlock]]] = {}
    for block in _ordered_blocks(ocr_blocks):
        grouped_by_sample.setdefault(block.sample_group, {}).setdefault(block.window_id, []).append(block)

    for sample_group, window_map in grouped_by_sample.items():
        aggregate_parts: list[str] = []
        for window_id, blocks in sorted(window_map.items()):
            lines = [block.text for block in _ordered_blocks(blocks)]
            text = "\n".join(lines)
            path = output_dir / "screens" / sample_group / f"{window_id}.ocr.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
            aggregate_parts.append(f"[{window_id}]\n{text}")

        aggregate_path = output_dir / "screens" / sample_group / "ocr.txt"
        aggregate_path.write_text("\n\n".join(aggregate_parts), encoding="utf-8")
```

Update `write_ocr_outputs()` to call `_write_window_ocr_text_files()` and to write `taobao_comment_dedupe_audit.csv`.

- [ ] **Step 5: 运行窗口 OCR 输出测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py::test_ocr_result_to_blocks_keeps_window_metadata tests/taobao/test_comment_ocr.py::test_write_outputs_writes_window_ocr_text_and_group_aggregate -v
```

Expected:

```text
2 passed
```

- [ ] **Step 6: Commit**

Run:

```bash
git add tests/taobao/test_comment_ocr.py scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
git commit -m "feat: add window-aware taobao comment OCR evidence"
```

---

### Task 3: 让窗口级评论抽取产出窗口字段

**Files:**
- Modify: `tests/taobao/test_comment_ocr.py`
- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 写窗口字段透传测试**

Append this test:

```python
def test_extract_comment_rows_keeps_window_identity_fields():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", "01_comment_01.jpg", "01_comment_01_w02", 2, 1600, 4000, 1, "用户_45774816", 0.99, 24, 120, 200, 152, "windows/01/01_comment_01_w02.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", "01_comment_01.jpg", "01_comment_01_w02", 2, 1600, 4000, 2, "今天刚收到。口感还不错。", 0.99, 24, 230, 420, 320, "windows/01/01_comment_01_w02.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", "01_comment_01.jpg", "01_comment_01_w02", 2, 1600, 4000, 3, "1年前", 0.99, 24, 330, 120, 360, "windows/01/01_comment_01_w02.jpg"),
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

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/01/01_comment_01_w02.ocr.txt")

    row = result.comment_rows[0]
    assert row["source_comment_image"] == "01_comment_01.jpg"
    assert row["window_id"] == "01_comment_01_w02"
    assert row["window_index"] == "2"
    assert row["window_top"] == "1600"
    assert row["window_bottom"] == "4000"
```

- [ ] **Step 2: 扩展 COMMENT_COLUMNS 与 EXCLUSION_COLUMNS**

Update the schema constants:

```python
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
    "source_comment_image",
    "window_id",
    "window_index",
    "window_top",
    "window_bottom",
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
    "dedupe_key",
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
    "source_comment_image",
    "window_id",
    "window_index",
    "window_top",
    "window_bottom",
    "candidate_index",
    "excluded_text",
    "exclude_reason",
    "source_text",
    "parser_version",
    "notes",
]
```

- [ ] **Step 3: 在抽取结果里写入窗口字段**

Update `_build_exclusion_row()` and `_parse_comment_candidate()`:

```python
def _build_exclusion_row(
    record: ScreenshotManifestRecord,
    source_session_id: str,
    candidate: CommentCandidate,
    sample_block: OcrBlock,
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
        "source_comment_image": sample_block.source_comment_image,
        "window_id": sample_block.window_id,
        "window_index": str(sample_block.window_index),
        "window_top": str(sample_block.window_top),
        "window_bottom": str(sample_block.window_bottom),
        "candidate_index": str(candidate.candidate_index),
        "excluded_text": source_text,
        "exclude_reason": exclude_reason,
        "source_text": source_text,
        "parser_version": PARSER_VERSION,
        "notes": notes,
    }
```

And in `_parse_comment_candidate()` build comment rows like:

```python
sample_block = _ordered_blocks(candidate.blocks)[0]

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
    "source_comment_image": sample_block.source_comment_image,
    "window_id": sample_block.window_id,
    "window_index": str(sample_block.window_index),
    "window_top": str(sample_block.window_top),
    "window_bottom": str(sample_block.window_bottom),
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
    "raw_comment_time_text": comment_time_text,
    "raw_sku_text": sku_text,
    "raw_repurchase_text": repurchase_text,
    "raw_comment_tag_text": "",
    "raw_image_marker_text": image_text,
    "raw_followup_text": followup_text,
    "raw_followup_time_text": followup_time_text,
    "raw_like_count_text": like_text,
    "raw_seller_reply_text": seller_reply_text,
    "raw_extra_metadata_text": "",
    "comment_source_text": source_text,
    "dedupe_key": "",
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
```

Update all `_build_exclusion_row()` call sites accordingly.

- [ ] **Step 4: 支持相对时间文本**

Make `_extract_date_and_sku()` return relative time if no absolute date is present:

```python
def _extract_date_and_sku(texts: list[str]) -> tuple[str, str]:
    for text in texts:
        date_match = DATE_RE.search(text)
        sku_match = SKU_RE.search(text)
        if date_match or sku_match:
            return (
                clean_text(date_match.group(1)) if date_match else "",
                clean_text(sku_match.group(1)) if sku_match else "",
            )
    relative_time = next((clean_text(text) for text in texts if RELATIVE_TIME_RE.search(text)), "")
    return relative_time, ""
```

- [ ] **Step 5: 运行窗口字段测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py::test_extract_comment_rows_keeps_window_identity_fields -v
```

Expected:

```text
1 passed
```

- [ ] **Step 6: Commit**

Run:

```bash
git add tests/taobao/test_comment_ocr.py scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
git commit -m "feat: add window metadata to taobao comment rows"
```

---

### Task 4: 实现跨窗口去重与 dedupe audit

**Files:**
- Modify: `tests/taobao/test_comment_ocr.py`
- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 先写 dedupe 失败测试**

Append these tests:

```python
def test_build_dedupe_key_normalizes_user_time_and_comment_prefix():
    core = load_core_module()
    row = {
        "sample_group": "01",
        "raw_user_text": "用户_45774816 ",
        "raw_comment_time_text": "1年前",
        "raw_comment_text": "今天刚收到。口感还不错，个头也比去年的大。",
    }

    key = core.build_dedupe_key(row)

    assert key.startswith("01|用户_45774816|1年前|今天刚收到口感还不错")


def test_dedupe_comment_rows_keeps_more_complete_row_and_writes_audit():
    core = load_core_module()
    rows = [
        {
            "sample_group": "01",
            "window_id": "01_comment_01_w03",
            "window_index": "3",
            "raw_user_text": "用户_45774816",
            "raw_comment_time_text": "1年前",
            "raw_comment_text": "今天刚收到。口感还不错，个头也比去年的大。",
            "raw_seller_reply_text": "",
            "parse_confidence": "medium",
            "comment_source_text": "A",
            "comment_id": "",
        },
        {
            "sample_group": "01",
            "window_id": "01_comment_01_w04",
            "window_index": "4",
            "raw_user_text": "用户_45774816",
            "raw_comment_time_text": "1年前",
            "raw_comment_text": "今天刚收到。口感还不错，个头也比去年的大。",
            "raw_seller_reply_text": "商家回复: 感谢支持",
            "parse_confidence": "high",
            "comment_source_text": "A | 商家回复: 感谢支持",
            "comment_id": "",
        },
    ]

    kept_rows, audit_rows = core.dedupe_comment_rows(rows)

    assert len(kept_rows) == 1
    assert kept_rows[0]["window_id"] == "01_comment_01_w04"
    assert kept_rows[0]["raw_seller_reply_text"] == "商家回复: 感谢支持"
    assert kept_rows[0]["dedupe_key"]
    assert len(audit_rows) == 1
    assert audit_rows[0]["dropped_window_id"] == "01_comment_01_w03"
```

- [ ] **Step 2: 实现 dedupe key 与排序优先级**

Add:

```python
DEDUPE_AUDIT_COLUMNS = [
    "sample_group",
    "kept_comment_id",
    "dropped_window_id",
    "dropped_comment_source_text",
    "dedupe_key",
    "dedupe_reason",
]


def _normalize_for_key(value: str) -> str:
    text = clean_text(value)
    text = re.sub(r"[，,。.!！?？:：;；\\-|丨|\\[\\]\\(\\)]", "", text)
    return text


def build_dedupe_key(row: dict[str, str]) -> str:
    prefix = _normalize_for_key(row.get("raw_comment_text", ""))[:30]
    return "|".join(
        [
            _normalize_for_key(row.get("sample_group", "")),
            _normalize_for_key(row.get("raw_user_text", "")),
            _normalize_for_key(row.get("raw_comment_time_text", "")),
            prefix,
        ]
    )


def _confidence_rank(value: str) -> int:
    return {"high": 3, "medium": 2, "low": 1}.get(value, 0)


def _row_completeness_score(row: dict[str, str]) -> tuple[int, int, int, int]:
    field_count = sum(
        1
        for name in [
            "raw_user_text",
            "raw_comment_time_text",
            "raw_sku_text",
            "raw_image_marker_text",
            "raw_followup_text",
            "raw_seller_reply_text",
        ]
        if clean_text(row.get(name, ""))
    )
    return (
        _confidence_rank(row.get("parse_confidence", "")),
        len(clean_text(row.get("raw_comment_text", ""))),
        field_count,
        len(clean_text(row.get("comment_source_text", ""))),
    )
```

- [ ] **Step 3: 实现去重函数**

Add:

```python
def dedupe_comment_rows(rows: list[dict[str, str]]) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        key = build_dedupe_key(row)
        row["dedupe_key"] = key
        grouped.setdefault(key, []).append(row)

    kept_rows: list[dict[str, str]] = []
    audit_rows: list[dict[str, str]] = []

    for key, group in grouped.items():
        ordered = sorted(
            group,
            key=lambda row: (
                _row_completeness_score(row),
                -int(row.get("window_index", "999") or "999"),
            ),
            reverse=True,
        )
        kept = ordered[0]
        kept_rows.append(kept)
        for dropped in ordered[1:]:
            audit_rows.append(
                {
                    "sample_group": kept.get("sample_group", ""),
                    "kept_comment_id": kept.get("comment_id", ""),
                    "dropped_window_id": dropped.get("window_id", ""),
                    "dropped_comment_source_text": dropped.get("comment_source_text", ""),
                    "dedupe_key": key,
                    "dedupe_reason": "overlap_duplicate",
                }
            )
    return kept_rows, audit_rows
```

- [ ] **Step 4: 让 comment_id 在 dedupe 后生成**

Update `extract_comment_rows()` to stop assigning final `comment_id`, and add a new helper:

```python
def assign_comment_ids(
    *,
    brand_slug: str,
    platform: str,
    sample_group: str,
    rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    for index, row in enumerate(rows, start=1):
        row["comment_index"] = str(index)
        row["comment_id"] = f"{brand_slug}_{platform}_comment_{sample_group}_{index:04d}"
    return rows
```

CLI 侧 later 在 dedupe 完成之后调用这一步。

- [ ] **Step 5: 运行 dedupe 测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py::test_build_dedupe_key_normalizes_user_time_and_comment_prefix tests/taobao/test_comment_ocr.py::test_dedupe_comment_rows_keeps_more_complete_row_and_writes_audit -v
```

Expected:

```text
2 passed
```

- [ ] **Step 6: Commit**

Run:

```bash
git add tests/taobao/test_comment_ocr.py scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
git commit -m "feat: dedupe overlapping taobao comment windows"
```

---

### Task 5: 更新 CLI 为分窗 OCR 流程

**Files:**
- Modify: `tests/taobao/test_comment_ocr_cli.py`
- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
- Modify: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

- [ ] **Step 1: 先写 CLI 端到端失败测试**

Append this test to `tests/taobao/test_comment_ocr_cli.py`:

```python
def test_run_extraction_slices_windows_and_dedupes_overlap(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"
    write_session(session_root)
    write_detail_csv(module.default_detail_csv_path(session_root))

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    monkeypatch.setattr(
        module.core,
        "build_comment_windows",
        lambda **kwargs: [
            module.core.CommentWindow("01", "01_comment_01.jpg", "01_comment_01_w01", 1, 0, 2400, 1256, 5200),
            module.core.CommentWindow("01", "01_comment_01.jpg", "01_comment_01_w02", 2, 1600, 4000, 1256, 5200),
        ],
    )
    monkeypatch.setattr(
        module.core,
        "write_window_images",
        lambda source_image_path, output_dir, windows: [output_dir / f"{window.window_id}.jpg" for window in windows],
    )

    def fake_run_ocr_image(engine, image_path):
        if image_path.name.endswith("w01.jpg"):
            return [
                [[[24, 120], [200, 120], [200, 152], [24, 152]], "用户_45774816", 0.99],
                [[[24, 230], [420, 230], [420, 320], [24, 320]], "今天刚收到。口感还不错。", 0.99],
                [[[24, 330], [120, 330], [120, 360], [24, 360]], "1年前", 0.99],
            ]
        return [
            [[[24, 120], [200, 120], [200, 152], [24, 152]], "用户_45774816", 0.99],
            [[[24, 230], [420, 230], [420, 320], [24, 320]], "今天刚收到。口感还不错。", 0.99],
            [[[24, 330], [220, 330], [220, 360], [24, 360]], "商家回复: 感谢支持", 0.99],
            [[[24, 380], [120, 380], [120, 410], [24, 410]], "1年前", 0.99],
        ]

    monkeypatch.setattr(module, "run_ocr_image", fake_run_ocr_image)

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
    audit_rows = list(csv.DictReader(written.dedupe_audit_csv.open(encoding="utf-8-sig")))

    assert len(comment_rows) == 1
    assert comment_rows[0]["raw_seller_reply_text"] == "商家回复: 感谢支持"
    assert comment_rows[0]["window_id"] == "01_comment_01_w02"
    assert len(audit_rows) == 1
    assert audit_rows[0]["dropped_window_id"] == "01_comment_01_w01"
```

- [ ] **Step 2: 为 CLI 增加固定窗口参数与切窗调用**

Update `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`:

```python
WINDOW_HEIGHT = 2400
WINDOW_STEP = 1600
```

Inside `run_extraction()` replace full-image OCR loop with:

```python
from PIL import Image

    dedupe_audit_rows: list[dict[str, str]] = []
    for record in records:
        image_path = session_root / record.relative_path
        with Image.open(image_path) as image:
            windows = core.build_comment_windows(
                sample_group=record.sample_group,
                comment_file_name=record.file_name,
                image_width=image.width,
                image_height=image.height,
                window_height=WINDOW_HEIGHT,
                step=WINDOW_STEP,
            )

        window_dir = output_dir / "windows" / record.sample_group
        window_paths = core.write_window_images(
            source_image_path=image_path,
            output_dir=window_dir,
            windows=windows,
        )

        sample_window_rows: list[dict[str, str]] = []
        sample_exclusion_rows: list[dict[str, str]] = []
        for window, window_path in zip(windows, window_paths):
            ocr_result = run_ocr_image(engine, window_path)
            blocks = core.ocr_result_to_blocks(
                source_session_id=source_session_id,
                sample_group=record.sample_group,
                page_type=record.page_type,
                capture_index=record.capture_index,
                source_comment_image=record.file_name,
                window_id=window.window_id,
                window_index=window.window_index,
                window_top=window.window_top,
                window_bottom=window.window_bottom,
                screenshot_path=f"windows/{record.sample_group}/{window.file_name}",
                ocr_result=ocr_result,
                min_confidence=float(args.min_confidence),
            )
            ocr_path = f"screens/{record.sample_group}/{window.window_id}.ocr.txt"
            extracted = core.extract_comment_rows(record, blocks, detail_lookup=detail_lookup, ocr_path=ocr_path)
            all_blocks.extend(blocks)
            sample_window_rows.extend(extracted.comment_rows)
            sample_exclusion_rows.extend(extracted.exclusion_rows)

        deduped_rows, sample_audit_rows = core.dedupe_comment_rows(sample_window_rows)
        deduped_rows = core.assign_comment_ids(
            brand_slug=record.brand_slug,
            platform=record.platform,
            sample_group=record.sample_group,
            rows=deduped_rows,
        )
        for audit in sample_audit_rows:
            kept_comment_id = next(
                row["comment_id"]
                for row in deduped_rows
                if row["dedupe_key"] == audit["dedupe_key"]
            )
            audit["kept_comment_id"] = kept_comment_id

        comment_rows.extend(deduped_rows)
        exclusion_rows.extend(sample_exclusion_rows)
        dedupe_audit_rows.extend(sample_audit_rows)
```

- [ ] **Step 3: 更新 metadata 和 write_ocr_outputs 调用**

Update the final write call:

```python
    return core.write_ocr_outputs(
        output_dir=output_dir,
        ocr_blocks=all_blocks,
        comment_rows=comment_rows,
        exclusion_rows=exclusion_rows,
        dedupe_audit_rows=dedupe_audit_rows,
        metadata={
            "source_session_id": source_session_id,
            "source_session_root": str(session_root),
            "detail_csv_path": str(detail_csv),
            "brand_slug": str(source_metadata.get("brand_slug", "")),
            "brand_name": str(source_metadata.get("brand_name", "")),
            "platform": "taobao",
            "stage_name": "manual_screenshot_comment_windowed_ocr",
            "ocr_engine": "rapidocr_onnxruntime",
            "min_confidence": float(args.min_confidence),
            "comment_image_count": len(records),
            "window_height": WINDOW_HEIGHT,
            "window_step": WINDOW_STEP,
            "window_overlap": WINDOW_HEIGHT - WINDOW_STEP,
            "window_count": len({block.window_id for block in all_blocks}),
            "ocr_block_count": len(all_blocks),
            "comment_row_count": len(comment_rows),
            "exclusion_row_count": len(exclusion_rows),
            "dedupe_audit_row_count": len(dedupe_audit_rows),
            "parser_version": core.PARSER_VERSION,
            "created_at": capture_time_text(),
            "notes": "Long comment screenshots are sliced into overlapping windows before OCR. Final comment rows are deduped across overlapping windows.",
        },
    )
```

- [ ] **Step 4: 运行 CLI 测试**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr_cli.py -v
```

Expected:

```text
4 passed
```

- [ ] **Step 5: Commit**

Run:

```bash
git add tests/taobao/test_comment_ocr_cli.py scripts/taobao/06_extract_comments_from_screenshots_ocr.py scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
git commit -m "feat: run taobao comment OCR per window"
```

---

### Task 6: 回归测试与单图探测验证

**Files:**
- Modify if needed: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`
- Modify if needed: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
- Modify if needed: `tests/taobao/test_comment_ocr.py`
- Modify if needed: `tests/taobao/test_comment_ocr_cli.py`

- [ ] **Step 1: 跑评论页测试全集**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao/test_comment_ocr.py tests/taobao/test_comment_ocr_cli.py -v
```

Expected:

```text
all tests in the two files pass
```

- [ ] **Step 2: 跑 taobao 测试全集**

Run:

```bash
./.venv/bin/python -m pytest tests/taobao -v
```

Expected:

```text
all taobao tests pass
```

- [ ] **Step 3: 对 `01_comment_01.jpg` 做单图 probe**

Run:

```bash
./.venv/bin/python scripts/taobao/06_extract_comments_from_screenshots_ocr.py \
  --session-root data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture \
  --max-images 1 \
  --overwrite
```

Expected:

- 在 `windows/01/` 下生成多个 `01_comment_01_w*.jpg`
- 在 `screens/01/` 下生成多个 `01_comment_01_w*.ocr.txt`
- `taobao_comment_raw_ocr.csv` 中 `sample_group=01` 的评论文本可读性明显高于整图 OCR 版本

- [ ] **Step 4: 手工检查窗口 OCR 是否恢复真实评论文本**

Run:

```bash
./.venv/bin/python - <<'PY'
import csv
from pathlib import Path
base = Path("data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture")
with (base / "taobao_comment_raw_ocr.csv").open(encoding="utf-8-sig", newline="") as handle:
    rows = [row for row in csv.DictReader(handle) if row["sample_group"] == "01"][:8]
for row in rows:
    print({
        "window_id": row["window_id"],
        "raw_user_text": row["raw_user_text"],
        "raw_comment_text": row["raw_comment_text"],
        "raw_comment_time_text": row["raw_comment_time_text"],
        "parse_confidence": row["parse_confidence"],
    })
PY
```

Expected:

- 能看到接近真实评论内容的中文句子，而不是上一版那种伪中文乱码
- `window_id` 字段非空

- [ ] **Step 5: Commit**

Run:

```bash
git add tests/taobao/test_comment_ocr.py tests/taobao/test_comment_ocr_cli.py scripts/taobao/06_extract_comments_from_screenshots_ocr.py scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
git commit -m "fix: refine windowed taobao comment OCR rules"
```

If no changes were needed after probe review, skip this commit.

---

### Task 7: 跑完整 40 张评论图并验证输出

**Files:**
- Output only under `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/`

- [ ] **Step 1: 清理旧输出**

Run:

```bash
rm -rf data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture
```

Expected:

```text
output directory removed
```

- [ ] **Step 2: 跑完整分窗 OCR**

Run:

```bash
./.venv/bin/python scripts/taobao/06_extract_comments_from_screenshots_ocr.py \
  --session-root data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture
```

Expected:

- 处理全部 40 张评论图
- 为每个样本组创建 `windows/<sample_group>/`
- 输出 `taobao_comment_dedupe_audit.csv`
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
print("dedupe_audit_rows", count_rows(base / "taobao_comment_dedupe_audit.csv"))
print("ocr_blocks", count_rows(base / "ocr_text_by_screenshot.csv"))
print("comment_image_count", metadata["comment_image_count"])
print("window_count", metadata["window_count"])
PY
```

Expected:

- `comment_image_count` 为 `40`
- `window_count` 大于 `40`
- `dedupe_audit_rows` 大于 `0`
- `comment_rows` 大于 `0`

- [ ] **Step 4: 抽查样本组 `01`、`10`、`20`**

Run:

```bash
./.venv/bin/python - <<'PY'
import csv
from pathlib import Path
base = Path("data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/taobao_comment_raw_ocr.csv")
with base.open(encoding="utf-8-sig", newline="") as handle:
    rows = list(csv.DictReader(handle))
for sample_group in ["01", "10", "20"]:
    sample_rows = [row for row in rows if row["sample_group"] == sample_group][:3]
    print("sample_group", sample_group, "rows", len(sample_rows))
    for row in sample_rows:
        print({
            "window_id": row["window_id"],
            "detail_title_text": row["detail_title_text"],
            "raw_user_text": row["raw_user_text"],
            "raw_comment_text": row["raw_comment_text"],
            "dedupe_key": row["dedupe_key"],
            "parse_confidence": row["parse_confidence"],
        })
PY
```

Expected:

- `window_id` 非空
- 评论文本可读性高于整图 OCR 版本
- `dedupe_key` 非空

---

### Task 8: 全量回归与收尾

**Files:**
- Review: `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`
- Review: `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`
- Review: `tests/taobao/test_comment_ocr.py`
- Review: `tests/taobao/test_comment_ocr_cli.py`
- Review: generated windowed OCR outputs

- [ ] **Step 1: 跑全 repo 测试**

Run:

```bash
./.venv/bin/python -m pytest tests -v
```

Expected:

```text
all repo tests pass
```

- [ ] **Step 2: 做计划自检**

Verify manually:

- 代码不再对整张评论长图直接 OCR
- 窗口参数固定为 `2400 / 1600`
- 窗口图保留在 `windows/`
- 每个窗口有对应 `.ocr.txt`
- 主表、排除表、OCR blocks 都带窗口字段
- 去重后才生成最终 `comment_id`
- 输出包含 `taobao_comment_dedupe_audit.csv`

- [ ] **Step 3: 汇总并准备进入完成分支流程**

Report:

- 变更文件清单
- 测试命令和通过情况
- 40 张全量运行的输出规模
- 仍需人工复核的剩余风险，例如窗口内错切或 detail-top 上游为空

At this point implementation is complete and ready for `finishing-a-development-branch`.
