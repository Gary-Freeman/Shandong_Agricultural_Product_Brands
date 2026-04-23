# Taobao Sales Analysis Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reusable Taobao sales-analysis pipeline for the 4 active Shandong agricultural brands, producing per-brand sales fact tables plus cross-brand summary outputs without breaking the existing comment-seed workflow.

**Architecture:** Keep the current raw listings -> cleaned listings -> downstream targets pattern, but refactor the Taobao logic around a canonical schema driven by `data/master/brand_catalog.csv` and `config/brands.yaml`. Create importable helper modules for cleaning, sales-fact generation, report aggregation, and active-brand orchestration, while keeping the numbered CLI entry scripts as thin wrappers.

**Tech Stack:** Python 3, pandas, pytest, PyYAML

---

> Repository note: `e:\Projects\Shandong_Agricultural_Product_Brands` is currently not a Git repository. Keep the commit/checkpoint steps in this plan, but if `git rev-parse --show-toplevel` fails with `not a git repository`, record the checkpoint in this plan file instead of creating a commit.

### Task 1: Add Shared Taobao Schema Utilities

**Files:**
- Create: `scripts/taobao/__init__.py`
- Create: `scripts/taobao/_shared.py`
- Create: `tests/taobao/__init__.py`
- Create: `tests/taobao/test_shared.py`

- [ ] **Step 1: Write the failing shared-utility tests**

```python
import pandas as pd
from scripts.taobao._shared import canonicalize_columns, estimate_sales, normalize_item_id

def test_canonicalize_columns_handles_header_variants():
    raw_df = pd.DataFrame(columns=["关键词", "搴楅摵鍚嶇О", "鍟嗗搧id", "商品链接", "付款人数"])
    normalized = canonicalize_columns(raw_df)
    assert {"search_keyword", "shop_name", "item_id", "item_url", "sales_text"}.issubset(normalized.columns)

def test_normalize_item_id_prefers_id_then_url():
    assert normalize_item_id("123456.0", "") == "123456"
    assert normalize_item_id("", "https://item.taobao.com/item.htm?id=99887766") == "99887766"

def test_estimate_sales_parses_text():
    assert estimate_sales("28人付款") == 28
    assert estimate_sales("3万+人付款") == 35000
    assert estimate_sales("") is None
```

- [ ] **Step 2: Run the shared-utility tests to verify they fail**

Run: `pytest tests/taobao/test_shared.py -v`
Expected: FAIL with `ModuleNotFoundError` or missing symbols.

- [ ] **Step 3: Implement the shared schema helpers**

Create `scripts/taobao/__init__.py`:

```python
"""Taobao pipeline helpers and CLI entry points for this project."""
```

Create `tests/taobao/__init__.py`:

```python
"""Pytest package for Taobao pipeline tests."""
```

Create `scripts/taobao/_shared.py`:

```python
from __future__ import annotations
import re
from pathlib import Path
import pandas as pd

COLUMN_ALIASES = {
    "关键词": "search_keyword", "鍏抽敭璇?": "search_keyword",
    "店铺名称": "shop_name", "搴楅摵鍚嶇О": "shop_name",
    "店铺链接": "shop_url", "搴楅摵閾炬帴": "shop_url",
    "地理位置": "shop_location", "鍦扮悊浣嶇疆": "shop_location",
    "产品名称": "product_title", "浜у搧鍚嶇О": "product_title",
    "产品价格": "price_text", "浜у搧浠锋牸": "price_text",
    "付款人数": "sales_text", "浠樻浜烘暟": "sales_text",
    "图片地址": "image_url", "鍥剧墖鍦板潃": "image_url",
    "商品链接": "item_url", "鍟嗗搧閾炬帴": "item_url",
    "商品id": "item_id", "鍟嗗搧id": "item_id",
    "当前页面网址": "current_page_url", "褰撳墠椤甸潰缃戝潃": "current_page_url",
    "当前时间": "capture_time", "褰撳墠鏃堕棿": "capture_time",
    "页码": "page_no", "椤电爜": "page_no",
}
CANONICAL_COLUMNS = ["search_keyword", "shop_name", "shop_url", "shop_location", "product_title", "price_text", "sales_text", "image_url", "item_url", "item_id", "current_page_url", "capture_time", "page_no"]

def read_csv_auto(path: str | Path) -> pd.DataFrame:
    csv_path = Path(path)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")
    last_error = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return pd.read_csv(csv_path, encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc
    raise ValueError(f"Could not detect CSV encoding for {csv_path}: {last_error}")

def write_csv(df: pd.DataFrame, path: str | Path) -> None:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")

def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    return re.sub(r"\s+", " ", str(value).replace("\u3000", " ").replace("\xa0", " ")).strip()

def canonicalize_columns(df: pd.DataFrame) -> pd.DataFrame:
    renamed = df.rename(columns={column: COLUMN_ALIASES.get(str(column).strip(), str(column).strip()) for column in df.columns}).copy()
    for column in CANONICAL_COLUMNS:
        if column not in renamed.columns:
            renamed[column] = ""
    return renamed

def normalize_item_id(item_id: object, item_url: object) -> str:
    item_id_text = clean_text(item_id)
    if item_id_text and item_id_text.lower() != "nan":
        if re.fullmatch(r"\d+\.0", item_id_text):
            item_id_text = item_id_text[:-2]
        return item_id_text
    match = re.search(r"[?&]id=(\d+)", clean_text(item_url))
    return match.group(1) if match else ""

def parse_price(price_text: object) -> float | None:
    match = re.search(r"(\d+(?:\.\d+)?)", clean_text(price_text).replace(",", ""))
    return float(match.group(1)) if match else None

def estimate_sales(sales_text: object) -> int | None:
    text = clean_text(sales_text)
    if not text:
        return None
    wan_match = re.search(r"(\d+(?:\.\d+)?)\s*万\+?\s*人付款", text)
    if wan_match:
        return int(float(wan_match.group(1)) * 10000 + 5000)
    plus_match = re.search(r"(\d+)\+\s*人付款", text)
    if plus_match:
        return int(plus_match.group(1))
    exact_match = re.search(r"(\d+)\s*人付款", text)
    if exact_match:
        return int(exact_match.group(1))
    return None

def split_pipe_keywords(value: object) -> list[str]:
    text = clean_text(value)
    return [part for part in text.split("|") if part] if text else []

def load_brand_row(catalog_path: str | Path, brand_slug: str) -> dict[str, object]:
    catalog = pd.read_csv(catalog_path, encoding="utf-8-sig")
    matched = catalog.loc[catalog["brand_slug"] == brand_slug]
    if matched.empty:
        raise KeyError(f"Brand slug not found in catalog: {brand_slug}")
    return matched.iloc[0].to_dict()

def guess_store_type(item_url: object) -> str:
    url = clean_text(item_url)
    if "detail.tmall.com" in url:
        return "tmall"
    if "item.taobao.com" in url:
        return "taobao"
    return "unknown"
```

- [ ] **Step 4: Run the shared-utility tests to verify they pass**

Run: `pytest tests/taobao/test_shared.py -v`
Expected: PASS with 3 passed tests.

- [ ] **Step 5: Checkpoint the shared utility task**

Run:

```bash
git rev-parse --show-toplevel
git add scripts/taobao/__init__.py scripts/taobao/_shared.py tests/taobao/__init__.py tests/taobao/test_shared.py
git commit -m "feat: add shared taobao schema utilities"
```

Expected: if Git has been initialized, a commit is created; if not, record `Task 1 complete` with the date in this plan file and continue.

### Task 2: Refactor Listings Cleaning Around the Canonical Schema

**Files:**
- Create: `scripts/taobao/_clean_listings.py`
- Create: `scripts/taobao/_comment_targets.py`
- Modify: `scripts/taobao/02_clean_listings.py`
- Modify: `scripts/taobao/03_build_comment_targets.py`
- Create: `tests/taobao/test_clean_listings.py`
- Create: `tests/taobao/test_comment_targets.py`

- [ ] **Step 1: Write the failing cleaning and comment-target tests**

Create `tests/taobao/test_clean_listings.py`:

```python
import pandas as pd
from scripts.taobao._clean_listings import clean_listings

BRAND_ROW = {
    "brand_id": "SD001",
    "brand_slug": "zhangqiu_dacong",
    "brand_name_zh": "章丘大葱",
    "city": "济南市",
    "category": "vegetable",
    "category_lv1": "蔬菜",
    "category_lv2": "葱类",
    "primary_keywords": "章丘|大葱",
    "search_keyword_main": "章丘大葱",
    "exclude_keywords": "土豆丝",
}

def test_clean_listings_deduplicates_rows_and_marks_relevance():
    raw_df = pd.DataFrame([
        {"关键词": "章丘大葱", "店铺名称": "A店", "产品名称": "章丘大葱新鲜铁杆大葱", "产品价格": "¥20.00", "付款人数": "3万+人付款", "商品链接": "https://detail.tmall.com/item.htm?id=111", "商品id": "111.0", "当前时间": "2026-04-12 10:00:00"},
        {"关键词": "章丘大葱", "店铺名称": "A店", "产品名称": "章丘大葱新鲜铁杆大葱", "产品价格": "¥20.00", "付款人数": "3万+人付款", "商品链接": "https://detail.tmall.com/item.htm?id=111", "商品id": "111.0", "当前时间": "2026-04-12 10:00:00"},
        {"关键词": "章丘大葱", "店铺名称": "B店", "产品名称": "土豆丝调味大葱", "产品价格": "¥9.90", "付款人数": "28人付款", "商品链接": "https://item.taobao.com/item.htm?id=222", "商品id": "222", "当前时间": "2026-04-12 10:00:00"},
    ])
    cleaned_df, analysis_df = clean_listings(raw_df, BRAND_ROW, min_sales=10)
    assert len(cleaned_df) == 2
    assert analysis_df["product_id"].tolist() == ["111"]
    assert analysis_df.iloc[0]["is_relevant_title"] == 1
    assert cleaned_df.loc[cleaned_df["product_id"] == "222", "title_contains_excluded_keyword"].iat[0] == 1
```

Create `tests/taobao/test_comment_targets.py`:

```python
import pandas as pd
from scripts.taobao._comment_targets import build_comment_targets

def test_build_comment_targets_reads_canonical_cleaned_columns():
    cleaned_df = pd.DataFrame([{
        "brand_slug": "zhangqiu_dacong",
        "brand_name_zh": "章丘大葱",
        "item_key": "111",
        "item_url": "https://detail.tmall.com/item.htm?id=111",
        "product_title": "章丘大葱新鲜铁杆大葱",
        "shop_name": "A店",
        "sales_text": "3万+人付款",
        "sales_num_processed": 35000,
        "capture_time": "2026-04-12 10:00:00",
        "current_page_url": "https://s.taobao.com/search?q=%E7%AB%A0%E4%B8%98%E5%A4%A7%E8%91%B1",
    }])
    targets = build_comment_targets(cleaned_df, source_file="taobao_cleaned_full.csv")
    assert targets["platform"].tolist() == ["taobao"]
    assert targets["target_type"].tolist() == ["comment"]
    assert targets["product_id"].tolist() == ["111"]
```

- [ ] **Step 2: Run the cleaning and target tests to verify they fail**

Run: `pytest tests/taobao/test_clean_listings.py tests/taobao/test_comment_targets.py -v`
Expected: FAIL with `ModuleNotFoundError` for `_clean_listings` or `_comment_targets`.

- [ ] **Step 3: Implement canonical cleaning and comment-target modules**

Create `scripts/taobao/_clean_listings.py`:

```python
from __future__ import annotations
import pandas as pd
from scripts.taobao._shared import canonicalize_columns, clean_text, estimate_sales, normalize_item_id, parse_price, split_pipe_keywords

TEXT_COLUMNS = ["search_keyword", "shop_name", "shop_url", "shop_location", "product_title", "price_text", "sales_text", "image_url", "item_url", "current_page_url", "capture_time"]

def clean_listings(raw_df: pd.DataFrame, brand_row: dict[str, object], *, min_sales: int = 10) -> tuple[pd.DataFrame, pd.DataFrame]:
    df = canonicalize_columns(raw_df).copy()
    for column in TEXT_COLUMNS:
        df[column] = df[column].apply(clean_text)
    df = df[df["product_title"] != ""].copy()
    df["item_key"] = df.apply(lambda row: normalize_item_id(row.get("item_id"), row.get("item_url")), axis=1)
    df["product_id"] = df["item_key"]
    df["fallback_key"] = df["product_title"] + "||" + df["shop_name"] + "||" + df["price_text"]
    with_item_key = df[df["item_key"] != ""].drop_duplicates(subset=["item_key"], keep="first")
    without_item_key = df[df["item_key"] == ""].drop_duplicates(subset=["fallback_key"], keep="first")
    df = pd.concat([with_item_key, without_item_key], ignore_index=True)
    df["price_num"] = df["price_text"].apply(parse_price)
    df["sales_num_processed"] = df["sales_text"].apply(estimate_sales)
    primary_keywords = split_pipe_keywords(brand_row.get("primary_keywords", ""))
    exclude_keywords = split_pipe_keywords(brand_row.get("exclude_keywords", ""))
    search_keyword_main = clean_text(brand_row.get("search_keyword_main", ""))
    for field in ("brand_id", "brand_slug", "brand_name_zh", "city", "category", "category_lv1", "category_lv2"):
        df[field] = brand_row[field]
    df["title_contains_all_primary_keywords"] = df["product_title"].apply(lambda text: int(all(keyword in text for keyword in primary_keywords)) if primary_keywords else 1)
    df["title_contains_search_phrase"] = df["product_title"].apply(lambda text: int(search_keyword_main in text) if search_keyword_main else 0)
    df["title_contains_excluded_keyword"] = df["product_title"].apply(lambda text: int(any(keyword in text for keyword in exclude_keywords)) if exclude_keywords else 0)
    df["is_relevant_title"] = ((df["title_contains_all_primary_keywords"] == 1) & (df["title_contains_excluded_keyword"] == 0)).astype(int)
    df["sales_gt_min"] = df["sales_num_processed"].fillna(0).ge(min_sales).astype(int)
    df = df.sort_values(by=["sales_num_processed", "price_num"], ascending=[False, True], na_position="last")
    analysis_df = df[(df["is_relevant_title"] == 1) & (df["sales_gt_min"] == 1)].copy()
    return df, analysis_df
```

Create `scripts/taobao/_comment_targets.py`:

```python
from __future__ import annotations
import pandas as pd
from scripts.taobao._shared import clean_text

def build_comment_targets(cleaned_df: pd.DataFrame, *, source_file: str) -> pd.DataFrame:
    targets = cleaned_df.copy()
    targets["brand_name"] = targets["brand_name_zh"].apply(clean_text)
    targets["platform"] = "taobao"
    targets["target_type"] = "comment"
    targets["product_id"] = targets["item_key"].apply(clean_text)
    targets["product_url"] = targets["item_url"].apply(clean_text)
    targets["payment_text"] = targets["sales_text"].apply(clean_text)
    targets["source_file"] = source_file
    targets = targets[["brand_name", "platform", "target_type", "product_id", "product_url", "product_title", "shop_name", "payment_text", "sales_num_processed", "capture_time", "current_page_url", "source_file"]].copy()
    targets = targets[(targets["product_id"] != "") & (targets["product_url"] != "")]
    return targets.drop_duplicates(subset=["product_id"], keep="first")
```

Modify `scripts/taobao/02_clean_listings.py` and `scripts/taobao/03_build_comment_targets.py` into thin CLIs that load CSVs, call the new helper modules, and write `taobao_cleaned_full.csv`, `taobao_analysis_sample.csv`, and `comment_targets.csv`.

- [ ] **Step 4: Run the cleaning and target tests to verify they pass**

Run: `pytest tests/taobao/test_clean_listings.py tests/taobao/test_comment_targets.py -v`
Expected: PASS with 2 passed tests.

- [ ] **Step 5: Checkpoint the canonical cleaning task**

Run:

```bash
git rev-parse --show-toplevel
git add scripts/taobao/_clean_listings.py scripts/taobao/_comment_targets.py scripts/taobao/02_clean_listings.py scripts/taobao/03_build_comment_targets.py tests/taobao/test_clean_listings.py tests/taobao/test_comment_targets.py
git commit -m "feat: refactor taobao cleaning to canonical schema"
```

Expected: if Git has been initialized, a commit is created; if not, record `Task 2 complete` with the date in this plan file and continue.

### Task 3: Build the Per-Brand Taobao Sales Fact Table

**Files:**
- Create: `scripts/taobao/_sales_facts.py`
- Create: `scripts/taobao/04_build_sales_facts.py`
- Create: `tests/taobao/test_sales_facts.py`

- [ ] **Step 1: Write the failing sales-fact test**

Create `tests/taobao/test_sales_facts.py`:

```python
import pandas as pd
from scripts.taobao._sales_facts import build_sales_facts

BRAND_ROW = {
    "brand_id": "SD001",
    "brand_slug": "zhangqiu_dacong",
    "brand_name_zh": "章丘大葱",
    "city": "济南市",
    "category": "vegetable",
    "category_lv1": "蔬菜",
    "category_lv2": "葱类",
}

def test_build_sales_facts_adds_bands_and_proxy_metrics():
    cleaned_df = pd.DataFrame([{
        "brand_id": "SD001", "brand_slug": "zhangqiu_dacong", "brand_name_zh": "章丘大葱", "city": "济南市",
        "category": "vegetable", "category_lv1": "蔬菜", "category_lv2": "葱类", "search_keyword": "章丘大葱",
        "item_key": "111", "item_url": "https://detail.tmall.com/item.htm?id=111", "product_title": "章丘大葱新鲜铁杆大葱",
        "shop_name": "A店", "shop_url": "https://store.taobao.com/shop/view_shop.htm?id=1", "shop_location": "山东济南",
        "price_num": 20.0, "sales_text": "3万+人付款", "sales_num_processed": 35000, "capture_time": "2026-04-12 10:00:00",
        "is_relevant_title": 1, "title_contains_all_primary_keywords": 1, "title_contains_excluded_keyword": 0,
    }])
    facts = build_sales_facts(cleaned_df, BRAND_ROW, source_file="taobao_cleaned_full.csv")
    assert facts.iloc[0]["platform"] == "taobao"
    assert facts.iloc[0]["store_type"] == "tmall"
    assert facts.iloc[0]["is_tmall"] == 1
    assert facts.iloc[0]["sales_volume_est"] == 35000
    assert facts.iloc[0]["gmv_proxy"] == 700000.0
    assert facts.iloc[0]["sales_band"] == "10000+"
```

- [ ] **Step 2: Run the sales-fact test to verify it fails**

Run: `pytest tests/taobao/test_sales_facts.py -v`
Expected: FAIL with `ModuleNotFoundError` for `_sales_facts`.

- [ ] **Step 3: Implement the sales-fact builder and CLI**

Create `scripts/taobao/_sales_facts.py`:

```python
from __future__ import annotations
import pandas as pd
from scripts.taobao._shared import clean_text, guess_store_type

def label_price_band(price: float | None) -> str:
    if price is None or pd.isna(price):
        return "unknown"
    if price < 20:
        return "0-19.99"
    if price < 50:
        return "20-49.99"
    if price < 100:
        return "50-99.99"
    return "100+"

def label_sales_band(sales_volume: float | None) -> str:
    if sales_volume is None or pd.isna(sales_volume):
        return "unknown"
    if sales_volume < 100:
        return "1-99"
    if sales_volume < 1000:
        return "100-999"
    if sales_volume < 10000:
        return "1000-9999"
    return "10000+"

def build_sales_facts(cleaned_df: pd.DataFrame, brand_row: dict[str, object], *, source_file: str) -> pd.DataFrame:
    facts = cleaned_df.copy()
    facts["platform"] = "taobao"
    facts["capture_date"] = facts["capture_time"].astype(str).str.slice(0, 10)
    facts["product_id"] = facts["item_key"].apply(clean_text)
    facts["product_url"] = facts["item_url"].apply(clean_text)
    facts["price"] = facts["price_num"]
    facts["sales_volume_est"] = facts["sales_num_processed"]
    facts["gmv_proxy"] = facts["price"].fillna(0) * facts["sales_volume_est"].fillna(0)
    facts["store_type"] = facts["product_url"].apply(guess_store_type)
    facts["is_tmall"] = facts["store_type"].eq("tmall").astype(int)
    facts["price_band"] = facts["price"].apply(label_price_band)
    facts["sales_band"] = facts["sales_volume_est"].apply(label_sales_band)
    facts["source_file"] = source_file
    for field in ("brand_id", "brand_slug", "brand_name_zh", "city", "category", "category_lv1", "category_lv2"):
        if field not in facts.columns:
            facts[field] = brand_row[field]
    columns = ["brand_id", "brand_slug", "brand_name_zh", "city", "category", "category_lv1", "category_lv2", "platform", "capture_date", "search_keyword", "product_id", "product_url", "product_title", "shop_name", "shop_url", "shop_location", "store_type", "is_tmall", "price", "sales_text", "sales_volume_est", "gmv_proxy", "price_band", "sales_band", "title_contains_all_primary_keywords", "title_contains_excluded_keyword", "is_relevant_title", "source_file"]
    facts = facts[columns].copy()
    return facts.sort_values(by=["sales_volume_est", "price"], ascending=[False, True], na_position="last")
```

Create `scripts/taobao/04_build_sales_facts.py` as a thin CLI wrapper around `build_sales_facts`, reading `taobao_cleaned_full.csv` and writing `taobao_sales_facts.csv`.

- [ ] **Step 4: Run the sales-fact test to verify it passes**

Run: `pytest tests/taobao/test_sales_facts.py -v`
Expected: PASS with 1 passed test.

- [ ] **Step 5: Checkpoint the sales-fact task**

Run:

```bash
git rev-parse --show-toplevel
git add scripts/taobao/_sales_facts.py scripts/taobao/04_build_sales_facts.py tests/taobao/test_sales_facts.py
git commit -m "feat: add taobao sales fact builder"
```

Expected: if Git has been initialized, a commit is created; if not, record `Task 3 complete` with the date in this plan file and continue.

### Task 4: Aggregate Cross-Brand Sales Reports

**Files:**
- Create: `scripts/taobao/_sales_reports.py`
- Create: `scripts/taobao/05_build_sales_reports.py`
- Create: `tests/taobao/test_sales_reports.py`

- [ ] **Step 1: Write the failing report-aggregation test**

Create `tests/taobao/test_sales_reports.py`:

```python
import pandas as pd
from scripts.taobao._sales_reports import build_report_tables

def test_build_report_tables_returns_expected_views():
    facts_df = pd.DataFrame([
        {"brand_slug": "zhangqiu_dacong", "brand_name_zh": "章丘大葱", "category_lv1": "蔬菜", "category_lv2": "葱类", "shop_name": "A店", "product_id": "111", "product_title": "章丘大葱新鲜铁杆大葱", "price": 20.0, "sales_volume_est": 35000, "gmv_proxy": 700000.0, "is_tmall": 1},
        {"brand_slug": "laiwu_heizhu", "brand_name_zh": "莱芜黑猪", "category_lv1": "畜禽", "category_lv2": "猪肉", "shop_name": "B店", "product_id": "222", "product_title": "莱芜黑猪五花肉", "price": 59.0, "sales_volume_est": 280, "gmv_proxy": 16520.0, "is_tmall": 0},
    ])
    tables = build_report_tables(facts_df, top_n=1)
    assert set(tables) == {"brand_sales_summary", "category_sales_summary", "top_products"}
    assert len(tables["brand_sales_summary"]) == 2
    assert len(tables["category_sales_summary"]) == 2
    assert len(tables["top_products"]) == 1
```

- [ ] **Step 2: Run the report-aggregation test to verify it fails**

Run: `pytest tests/taobao/test_sales_reports.py -v`
Expected: FAIL with `ModuleNotFoundError` for `_sales_reports`.

- [ ] **Step 3: Implement the report builder and CLI**

Create `scripts/taobao/_sales_reports.py`:

```python
from __future__ import annotations
import pandas as pd

def build_brand_sales_summary(facts_df: pd.DataFrame) -> pd.DataFrame:
    summary = facts_df.groupby(["brand_slug", "brand_name_zh"], dropna=False).agg(
        listing_count=("product_id", "nunique"),
        shop_count=("shop_name", "nunique"),
        median_price=("price", "median"),
        total_sales_volume_est=("sales_volume_est", "sum"),
        total_gmv_proxy=("gmv_proxy", "sum"),
        tmall_listing_share=("is_tmall", "mean"),
    ).reset_index()
    return summary.sort_values(by="total_sales_volume_est", ascending=False)

def build_category_sales_summary(facts_df: pd.DataFrame) -> pd.DataFrame:
    summary = facts_df.groupby(["category_lv1", "category_lv2"], dropna=False).agg(
        listing_count=("product_id", "nunique"),
        brand_count=("brand_slug", "nunique"),
        total_sales_volume_est=("sales_volume_est", "sum"),
        total_gmv_proxy=("gmv_proxy", "sum"),
        median_price=("price", "median"),
    ).reset_index()
    return summary.sort_values(by=["category_lv1", "category_lv2"], ascending=[True, True])

def build_top_products(facts_df: pd.DataFrame, *, top_n: int = 20) -> pd.DataFrame:
    columns = ["brand_slug", "brand_name_zh", "product_id", "product_title", "shop_name", "price", "sales_volume_est", "gmv_proxy"]
    return facts_df.sort_values(by=["sales_volume_est", "gmv_proxy"], ascending=[False, False])[columns].head(top_n)

def build_report_tables(facts_df: pd.DataFrame, *, top_n: int = 20) -> dict[str, pd.DataFrame]:
    return {
        "brand_sales_summary": build_brand_sales_summary(facts_df),
        "category_sales_summary": build_category_sales_summary(facts_df),
        "top_products": build_top_products(facts_df, top_n=top_n),
    }
```

Create `scripts/taobao/05_build_sales_reports.py` as a thin CLI wrapper that concatenates one or more `taobao_sales_facts.csv` files and writes `brand_sales_summary.csv`, `category_sales_summary.csv`, and `top_products.csv`.

- [ ] **Step 4: Run the report-aggregation test to verify it passes**

Run: `pytest tests/taobao/test_sales_reports.py -v`
Expected: PASS with 1 passed test.

- [ ] **Step 5: Checkpoint the report-aggregation task**

Run:

```bash
git rev-parse --show-toplevel
git add scripts/taobao/_sales_reports.py scripts/taobao/05_build_sales_reports.py tests/taobao/test_sales_reports.py
git commit -m "feat: add taobao cross-brand sales reports"
```

Expected: if Git has been initialized, a commit is created; if not, record `Task 4 complete` with the date in this plan file and continue.

### Task 5: Add the Active-Brand Orchestrator and Documentation

**Files:**
- Create: `scripts/taobao/_run_sales_pipeline.py`
- Create: `scripts/taobao/06_run_sales_pipeline.py`
- Create: `tests/taobao/test_run_sales_pipeline.py`
- Modify: `docs/pipeline_flow/taobao_pipeline.md`
- Modify: `README.md`

- [ ] **Step 1: Write the failing end-to-end orchestration test**

Create `tests/taobao/test_run_sales_pipeline.py`:

```python
from pathlib import Path
import pandas as pd
from scripts.taobao._run_sales_pipeline import run_pipeline
from scripts.taobao._shared import write_csv

def test_run_pipeline_builds_brand_outputs_and_cross_brand_reports(tmp_path: Path):
    brand_catalog = pd.DataFrame([{
        "brand_id": "SD001", "brand_slug": "zhangqiu_dacong", "brand_name_zh": "章丘大葱", "city": "济南市",
        "category": "vegetable", "category_lv1": "蔬菜", "category_lv2": "葱类", "primary_keywords": "章丘|大葱",
        "search_keyword_main": "章丘大葱", "search_keyword_alt": "", "exclude_keywords": "", "status": "active",
    }])
    write_csv(brand_catalog, tmp_path / "data/master/brand_catalog.csv")
    brands_yaml = tmp_path / "config/brands.yaml"
    brands_yaml.parent.mkdir(parents=True, exist_ok=True)
    brands_yaml.write_text("brands:\n  - brand_id: SD001\n    slug: zhangqiu_dacong\n    status: active\n", encoding="utf-8")
    raw_df = pd.DataFrame([{"关键词": "章丘大葱", "店铺名称": "A店", "产品名称": "章丘大葱新鲜铁杆大葱", "产品价格": "¥20.00", "付款人数": "3万+人付款", "商品链接": "https://detail.tmall.com/item.htm?id=111", "商品id": "111", "当前时间": "2026-04-12 10:00:00"}])
    write_csv(raw_df, tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/listings/01_raw/taobao_listings_raw.csv")
    run_pipeline(repo_root=tmp_path, brands_config_path=tmp_path / "config/brands.yaml", brand_catalog_path=tmp_path / "data/master/brand_catalog.csv", min_sales=10, top_n=20, skip_missing_raw=True)
    assert (tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/listings/02_clean/taobao_cleaned_full.csv").exists()
    assert (tmp_path / "data/brands/zhangqiu_dacong/studies/02_sales_performance/input_views/taobao_sales_facts.csv").exists()
    assert (tmp_path / "outputs/taobao/active_brands/brand_sales_summary.csv").exists()
```

- [ ] **Step 2: Run the orchestration test to verify it fails**

Run: `pytest tests/taobao/test_run_sales_pipeline.py -v`
Expected: FAIL with `ModuleNotFoundError` for `_run_sales_pipeline`.

- [ ] **Step 3: Implement the orchestrator and update the docs**

Create `scripts/taobao/_run_sales_pipeline.py`:

```python
from __future__ import annotations
from pathlib import Path
import yaml
from scripts.taobao._clean_listings import clean_listings
from scripts.taobao._comment_targets import build_comment_targets
from scripts.taobao._sales_facts import build_sales_facts
from scripts.taobao._sales_reports import build_report_tables
from scripts.taobao._shared import load_brand_row, read_csv_auto, write_csv

def load_active_brand_slugs(brands_config_path: str | Path) -> list[str]:
    data = yaml.safe_load(Path(brands_config_path).read_text(encoding="utf-8")) or {}
    brands = data.get("brands", [])
    return [brand["slug"] for brand in brands if brand.get("status", "active") == "active"]

def run_pipeline(*, repo_root: str | Path, brands_config_path: str | Path, brand_catalog_path: str | Path, min_sales: int, top_n: int, skip_missing_raw: bool) -> None:
    root = Path(repo_root)
    fact_paths: list[Path] = []
    for brand_slug in load_active_brand_slugs(brands_config_path):
        brand_row = load_brand_row(brand_catalog_path, brand_slug)
        raw_path = root / f"data/brands/{brand_slug}/pipelines/taobao/listings/01_raw/taobao_listings_raw.csv"
        if not raw_path.exists():
            if skip_missing_raw:
                print(f"Skipping {brand_slug}: missing raw file {raw_path}")
                continue
            raise FileNotFoundError(raw_path)
        raw_df = read_csv_auto(raw_path)
        cleaned_df, analysis_df = clean_listings(raw_df, brand_row, min_sales=min_sales)
        clean_dir = root / f"data/brands/{brand_slug}/pipelines/taobao/listings/02_clean"
        write_csv(cleaned_df, clean_dir / "taobao_cleaned_full.csv")
        write_csv(analysis_df, clean_dir / "taobao_analysis_sample.csv")
        comment_targets = build_comment_targets(cleaned_df, source_file="taobao_cleaned_full.csv")
        write_csv(comment_targets, root / f"data/brands/{brand_slug}/pipelines/taobao/comments/01_seed_from_listings/comment_targets.csv")
        facts = build_sales_facts(cleaned_df, brand_row, source_file="taobao_cleaned_full.csv")
        facts_path = root / f"data/brands/{brand_slug}/studies/02_sales_performance/input_views/taobao_sales_facts.csv"
        write_csv(facts, facts_path)
        fact_paths.append(facts_path)
    if not fact_paths:
        raise ValueError("No sales fact files were generated; check active brands and raw inputs.")
    import pandas as pd
    all_facts = pd.concat([read_csv_auto(path) for path in fact_paths], ignore_index=True)
    tables = build_report_tables(all_facts, top_n=top_n)
    output_dir = root / "outputs/taobao/active_brands"
    for name, df in tables.items():
        write_csv(df, output_dir / f"{name}.csv")
```

Create `scripts/taobao/06_run_sales_pipeline.py` as a thin CLI wrapper around `run_pipeline` with `--repo-root`, `--brands-config`, `--brand-catalog`, `--min-sales`, `--top-n`, and `--skip-missing-raw` arguments.

Modify `docs/pipeline_flow/taobao_pipeline.md` to document `taobao_cleaned_full.csv`, `taobao_analysis_sample.csv`, `comment_targets.csv`, `taobao_sales_facts.csv`, and the `outputs/taobao/active_brands/` summary files.

Modify `README.md` to append a short `淘宝销售分析运行方式` section with:

```bash
python scripts/taobao/06_run_sales_pipeline.py --skip-missing-raw
```

- [ ] **Step 4: Run the orchestration test to verify it passes**

Run: `pytest tests/taobao/test_run_sales_pipeline.py -v`
Expected: PASS with 1 passed test.

- [ ] **Step 5: Checkpoint the orchestration and docs task**

Run:

```bash
git rev-parse --show-toplevel
git add scripts/taobao/_run_sales_pipeline.py scripts/taobao/06_run_sales_pipeline.py tests/taobao/test_run_sales_pipeline.py docs/pipeline_flow/taobao_pipeline.md README.md
git commit -m "feat: add taobao sales pipeline orchestrator"
```

Expected: if Git has been initialized, a commit is created; if not, record `Task 5 complete` with the date in this plan file and continue.

### Task 6: Verify the Pipeline in the Workspace

**Files:**
- Modify: `docs/superpowers/plans/2026-04-15-taobao-sales-analysis-pipeline.md`

- [ ] **Step 1: Run the full Taobao test suite**

Run: `pytest tests/taobao -v`
Expected: PASS with all Taobao tests passing.

- [ ] **Step 2: Run the active-brand Taobao sales pipeline**

Run: `python scripts/taobao/06_run_sales_pipeline.py --skip-missing-raw`
Expected: cleaned listings, sales facts, and cross-brand report CSVs are generated under `data/brands/*` and `outputs/taobao/active_brands/`.

- [ ] **Step 3: Spot-check the cross-brand report outputs**

Run: `Get-Content outputs\taobao\active_brands\brand_sales_summary.csv -TotalCount 5`
Expected: header row plus at least one brand summary row with `brand_slug`, `listing_count`, `total_sales_volume_est`, and `total_gmv_proxy`.

- [ ] **Step 4: Record verification notes in this plan file**

Append:

```markdown
## Verification Notes

- 2026-04-15: `pytest tests/taobao -v` passed.
- 2026-04-15: `python scripts/taobao/06_run_sales_pipeline.py --skip-missing-raw` generated updated outputs for the available active brands.
- 2026-04-15: Checked `outputs/taobao/active_brands/brand_sales_summary.csv`; schema looked correct.
```

- [ ] **Step 5: Checkpoint the verification task**

Run:

```bash
git rev-parse --show-toplevel
git add docs/superpowers/plans/2026-04-15-taobao-sales-analysis-pipeline.md outputs/taobao/active_brands
git commit -m "chore: verify taobao sales analysis pipeline"
```

Expected: if Git has been initialized, a commit is created; if not, keep the verification notes in the plan file and continue.
