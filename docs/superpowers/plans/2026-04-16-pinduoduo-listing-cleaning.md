# Pinduoduo Listing Cleaning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Pinduoduo `01_raw -> 02_clean` listing cleaner for Zhangqiu scallion data.

**Architecture:** Keep raw capture immutable and create a focused cleaner module plus a thin CLI wrapper. The cleaner reads brand-level raw CSV, adds relevance and dedupe diagnostics, writes full/analysis/exclusion CSV outputs, and leaves screenshot/XML evidence untouched.

**Tech Stack:** Python 3.11+, pandas, pytest, uv.

---

## File Structure

Create:

- `scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py`: reusable cleaning functions and `build_clean_outputs`.
- `scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py`: CLI entry point with default brand raw/clean paths.
- `tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py`: unit tests for relevance, price parsing, dedupe, and output files.
- `tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py`: CLI tests for direct execution and argument/path handling.

Do not modify `01_raw` data or capture scripts while implementing the cleaner.

## Task 1: Core Cleaner Module

**Files:**

- Create: `scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py`
- Create: `tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py`

- [ ] **Step 1: Write failing cleaner tests**

Create `tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py` with tests covering:

```python
from __future__ import annotations

import importlib
from pathlib import Path

import pandas as pd

core = importlib.import_module("scripts.pinduoduo.02_clean_zhangqiu_dacong_listings_core")
build_clean_outputs = core.build_clean_outputs
clean_text = core.clean_text
normalize_title = core.normalize_title
parse_price = core.parse_price


def test_parse_price_supports_pinduoduo_price_forms():
    assert parse_price("¥ 23") == 23.0
    assert parse_price("券后 ¥ 5.9") == 5.9
    assert parse_price("3.88") == 3.88
    assert parse_price("") is None


def test_normalize_title_removes_spacing_and_decoration():
    assert normalize_title("【新鲜】 山东 章丘 大葱 ") == "新鲜山东章丘大葱"


def test_build_clean_outputs_filters_geo_and_product_keywords_and_dedupes(tmp_path):
    raw_df = pd.DataFrame(
        [
            {
                "brand_slug": "zhangqiu_dacong",
                "platform": "pinduoduo",
                "search_keyword": "章丘大葱",
                "session_id": "s1",
                "screen_index": 3,
                "card_index": 1,
                "raw_title": "山东章丘大葱新鲜特级",
                "raw_price_text": "",
                "raw_heat_text": "",
                "raw_service_text": "",
                "source_text": "",
                "screenshot_path": "screens/old.png",
                "xml_path": "screens/old.xml",
                "capture_time": "2026-04-16T20:00:00+08:00",
            },
            {
                "brand_slug": "zhangqiu_dacong",
                "platform": "pinduoduo",
                "search_keyword": "章丘大葱",
                "session_id": "s2",
                "screen_index": 1,
                "card_index": 1,
                "raw_title": "【山东章丘大葱】新鲜特级",
                "raw_price_text": "券后 ¥ 5.9",
                "raw_heat_text": "全店总售128万+件",
                "raw_service_text": "坏了包赔",
                "source_text": "",
                "screenshot_path": "screens/new.png",
                "xml_path": "screens/new.xml",
                "capture_time": "2026-04-16T19:00:00+08:00",
            },
            {
                "brand_slug": "zhangqiu_dacong",
                "platform": "pinduoduo",
                "search_keyword": "章丘大葱",
                "session_id": "s2",
                "screen_index": 2,
                "card_index": 1,
                "raw_title": "铁杆大葱新鲜蔬菜",
                "raw_price_text": "¥ 3.8",
                "raw_heat_text": "已拼100件",
                "raw_service_text": "",
                "source_text": "",
                "screenshot_path": "",
                "xml_path": "",
                "capture_time": "2026-04-16T19:05:00+08:00",
            },
            {
                "brand_slug": "zhangqiu_dacong",
                "platform": "pinduoduo",
                "search_keyword": "章丘大葱",
                "session_id": "s2",
                "screen_index": 3,
                "card_index": 1,
                "raw_title": "山东大姜新鲜大块",
                "raw_price_text": "¥ 4",
                "raw_heat_text": "已拼200件",
                "raw_service_text": "",
                "source_text": "",
                "screenshot_path": "",
                "xml_path": "",
                "capture_time": "2026-04-16T19:06:00+08:00",
            },
            {
                "brand_slug": "zhangqiu_dacong",
                "platform": "pinduoduo",
                "search_keyword": "章丘大葱",
                "session_id": "s3",
                "screen_index": 1,
                "card_index": 1,
                "raw_title": "济南大葱种子高产",
                "raw_price_text": "¥ 9.9",
                "raw_heat_text": "",
                "raw_service_text": "",
                "source_text": "",
                "screenshot_path": "",
                "xml_path": "",
                "capture_time": "2026-04-16T19:07:00+08:00",
            },
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    assert len(full_df) == 5
    assert len(analysis_df) == 2
    assert set(analysis_df["raw_title"]) == {"【山东章丘大葱】新鲜特级", "济南大葱种子高产"}

    kept = analysis_df.loc[analysis_df["raw_title"] == "【山东章丘大葱】新鲜特级"].iloc[0]
    assert kept["price_value"] == 5.9
    assert kept["has_dacong"] == 1
    assert kept["has_shandong"] == 1
    assert kept["has_zhangqiu"] == 1
    assert kept["has_required_geo"] == 1
    assert kept["is_duplicate_kept"] == 1
    assert kept["duplicate_count"] == 2

    no_geo = full_df.loc[full_df["raw_title"] == "铁杆大葱新鲜蔬菜"].iloc[0]
    assert no_geo["exclude_reason"] == "missing_required_geo_keyword"

    no_product = full_df.loc[full_df["raw_title"] == "山东大姜新鲜大块"].iloc[0]
    assert no_product["exclude_reason"] == "missing_required_product_keyword"

    seed = analysis_df.loc[analysis_df["raw_title"] == "济南大葱种子高产"].iloc[0]
    assert seed["is_seed_or_growing_material"] == 1

    assert (tmp_path / "pinduoduo_cleaned_full.csv").exists()
    assert (tmp_path / "pinduoduo_analysis_sample.csv").exists()
    assert (tmp_path / "pinduoduo_exclusion_sample.csv").exists()
    assert set(exclusion_df["exclude_reason"]) == {
        "duplicate",
        "missing_required_geo_keyword",
        "missing_required_product_keyword",
    }
```

- [ ] **Step 2: Run tests and confirm they fail**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py -v
```

Expected: fail because `scripts.pinduoduo.02_clean_zhangqiu_dacong_listings_core` does not exist.

- [ ] **Step 3: Implement `02_clean_zhangqiu_dacong_listings_core.py`**

Implement these public functions:

```python
RAW_COLUMNS = [...]
CLEAN_COLUMNS = [...]
PRODUCT_KEYWORD = "大葱"
GEO_KEYWORDS = ("山东", "章丘", "济南")
SEED_OR_GROWING_PATTERN = re.compile(r"种子|葱种|种苗|葱苗|苗")

def read_csv_auto(path: str | Path) -> pd.DataFrame: ...
def write_csv_strict(df: pd.DataFrame, path: str | Path) -> Path: ...
def clean_text(value: object) -> str: ...
def normalize_title(value: object) -> str: ...
def parse_price(value: object) -> float | None: ...
def build_clean_outputs(source: str | Path | pd.DataFrame, output_dir: str | Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]: ...
```

Implementation requirements:

- `read_csv_auto` tries `utf-8-sig`, `utf-8`, `gb18030`, `gbk`.
- `write_csv_strict` writes `utf-8-sig` and raises a helpful `PermissionError` if Excel/WPS locks the file.
- Missing raw columns are filled with empty strings.
- `normalized_title` removes whitespace and characters `【】[]（）()「」『』,，、:：;；!！?？`.
- `parse_price` returns the first number from the price text or `None`.
- `price_value` stores float values; `normalized_price` stores compact string such as `5.9`, `23`, or `missing_price`.
- `dedupe_key = normalized_title + "||" + normalized_price`.
- Sort duplicate groups by:
  - `raw_price_text` non-empty descending
  - `raw_heat_text` non-empty descending
  - `raw_service_text` non-empty descending
  - numeric `screen_index` ascending
  - `capture_time` ascending
  - `session_id` ascending
  - numeric `card_index` ascending
- Add `duplicate_count`, `dedupe_rank`, `is_duplicate_kept`.
- `exclude_reason` priority:
  - missing product keyword
  - missing geo keyword
  - duplicate
  - empty string if retained.
- `analysis_df` contains rows with `is_relevant_title == 1` and `is_duplicate_kept == 1`.
- `exclusion_df` contains rows where `exclude_reason != ""`.

- [ ] **Step 4: Verify cleaner tests pass**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git add scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py
git commit -m "feat: add pinduoduo listing cleaner"
```

## Task 2: CLI Entry Point

**Files:**

- Create: `scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py`
- Create: `tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py`

- [ ] **Step 1: Write failing CLI tests**

Create `tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py` with tests covering direct `--help`, argument parsing, and output file generation.

The CLI module should expose:

```python
def parse_args(argv: list[str] | None = None) -> argparse.Namespace: ...
def default_input_path(repo_root: Path, brand_slug: str) -> Path: ...
def default_output_dir(repo_root: Path, brand_slug: str) -> Path: ...
def run_cleaning(args: argparse.Namespace) -> tuple[Path, Path, Path]: ...
def main() -> None: ...
```

Direct execution must work from repo root:

```powershell
python scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py --help
```

- [ ] **Step 2: Run tests and confirm they fail**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py -v
```

Expected: fail because the CLI file does not exist.

- [ ] **Step 3: Implement `02_clean_zhangqiu_dacong_listings.py`**

Implementation requirements:

- Add repo root to `sys.path` when the file is run directly, matching `01_capture_listings_manual.py`.
- `--brand-slug` required.
- `--repo-root` defaults to `Path(".")`.
- `--input` optional; defaults to brand raw CSV.
- `--output-dir` optional; defaults to brand `02_clean`.
- `run_cleaning` calls `build_clean_outputs(input_path, output_dir=output_dir)`.
- Print concise Chinese summary with full/analysis/exclusion row counts and output directory.

- [ ] **Step 4: Verify CLI tests pass**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py -v
```

Expected: all tests pass.

- [ ] **Step 5: Commit**

```powershell
git add scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py
git commit -m "feat: add pinduoduo listing cleaner CLI"
```

## Task 3: Real Data Verification

**Files:**

- Modify only if needed: `docs/superpowers/plans/2026-04-16-pinduoduo-listing-cleaning.md`
- Create data output by running CLI after Tasks 1 and 2:
  - `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_cleaned_full.csv`
  - `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_analysis_sample.csv`
  - `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_exclusion_sample.csv`

- [ ] **Step 1: Profile current raw data**

Run:

```powershell
$raw = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv -Encoding utf8
"raw_rows=$($raw.Count)"
$raw | Group-Object session_id | Select-Object Name,Count
```

Expected: raw data includes trial sessions and can be read.

- [ ] **Step 2: Run all Pinduoduo tests**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo -v
```

Expected: all Pinduoduo tests pass.

- [ ] **Step 3: Run cleaner on real raw data**

Run:

```powershell
uv run --group dev python scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py --brand-slug zhangqiu_dacong --repo-root .
```

Expected: creates the three `02_clean` CSV files.

- [ ] **Step 4: Inspect output counts**

Run:

```powershell
$full = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_cleaned_full.csv -Encoding utf8
$analysis = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_analysis_sample.csv -Encoding utf8
$excluded = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_exclusion_sample.csv -Encoding utf8
"full=$($full.Count)"
"analysis=$($analysis.Count)"
"excluded=$($excluded.Count)"
$excluded | Group-Object exclude_reason | Select-Object Name,Count
```

Expected: `full` equals raw rows; `analysis` is smaller than full; exclusions include missing product/geography and duplicate rows.

- [ ] **Step 5: Commit real clean outputs**

```powershell
git add data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean
git commit -m "data: add pinduoduo cleaned listing outputs"
```

## Final Verification

After all tasks:

```powershell
uv run --group dev python -m pytest tests -v
```

Expected: all tests pass.
