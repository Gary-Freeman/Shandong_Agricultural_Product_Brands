from __future__ import annotations

"""
Legacy transition note:

This module belongs to the pre-restructuring sales-study workflow.
它是旧销售研究链路的一部分，当前仅保留为过渡兼容资产，
不再作为当前评价研究主线继续扩展。
"""

import re
from pathlib import Path
from typing import Any

import pandas as pd


TITLE_COLUMN = "\u4ea7\u54c1\u540d\u79f0"
PRICE_COLUMN = "\u4ea7\u54c1\u4ef7\u683c"
SALES_TEXT_COLUMN = "\u4ed8\u6b3e\u4eba\u6570"
ITEM_ID_COLUMN = "\u5546\u54c1id"
ITEM_URL_COLUMN = "\u5546\u54c1\u94fe\u63a5"
SHOP_COLUMN = "\u5e97\u94fa\u540d\u79f0"

ZHANGQIU_KEYWORD = "\u7ae0\u4e18"
DACONG_KEYWORD = "\u5927\u8471"
EXACT_PHRASE = "\u7ae0\u4e18\u5927\u8471"

SEED_RELATED_PATTERN = re.compile(
    r"\u79cd\u5b50|\u79cd\u82d7|\u79cd\u7c7d|\u8471\u82d7|\u82d7\u5b50|\u8471\u6839|\u8471\u79e7|\u80b2\u82d7|\u5e26\u6839|\u6839\u82d7|\u83dc\u7c7d|\u7c7d\u79cd",
)
OTHER_SCALLION_TYPE_PATTERN = re.compile(
    r"\u9e21\u817f\u8471|\u7f8a\u89d2\u8471|\u5c0f\u9999\u8471|\u6c99\u8471",
)


def read_csv_auto(path: str | Path) -> pd.DataFrame:
    csv_path = Path(path)
    if not csv_path.exists():
        raise FileNotFoundError(f"CSV file not found: {csv_path}")

    last_error: Exception | None = None
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return pd.read_csv(csv_path, encoding=encoding)
        except UnicodeDecodeError as exc:
            last_error = exc

    raise ValueError(f"Could not detect CSV encoding for {csv_path}: {last_error}")


def write_csv(df: pd.DataFrame, path: str | Path) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    cleaned = str(value).replace("\u3000", " ").replace("\xa0", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_item_id(item_id: object, item_url: object) -> str:
    item_id_text = clean_text(item_id)
    if item_id_text and item_id_text.lower() != "nan":
        if re.fullmatch(r"\d+\.0", item_id_text):
            item_id_text = item_id_text[:-2]
        return item_id_text

    item_url_text = clean_text(item_url)
    matched = re.search(r"[?&]id=(\d+)", item_url_text)
    return matched.group(1) if matched else ""


def _parse_price(value: object) -> float | None:
    text = clean_text(value)
    if not text:
        return None
    matched = re.search(r"(\d+(?:\.\d+)?)", text.replace(",", ""))
    return float(matched.group(1)) if matched else None


def _estimate_sales(value: object) -> int | None:
    text = clean_text(value)
    if not text:
        return None

    wan_match = re.search(r"(\d+(?:\.\d+)?)\s*\u4e07\s*\+?\s*\u4eba\u4ed8\u6b3e", text)
    if wan_match:
        return int(float(wan_match.group(1)) * 10000)

    plus_match = re.search(r"(\d+)\+\s*\u4eba\u4ed8\u6b3e", text)
    if plus_match:
        return int(plus_match.group(1))

    exact_match = re.search(r"(\d+)\s*\u4eba\u4ed8\u6b3e", text)
    if exact_match:
        return int(exact_match.group(1))

    return None


def _ensure_column(df: pd.DataFrame, column: str, default: Any = "") -> None:
    if column not in df.columns:
        df[column] = default


def _apply_text_cleaning(df: pd.DataFrame) -> pd.DataFrame:
    for column in (TITLE_COLUMN, PRICE_COLUMN, SALES_TEXT_COLUMN, ITEM_ID_COLUMN, ITEM_URL_COLUMN):
        _ensure_column(df, column, "")
        df[column] = df[column].apply(clean_text)
    return df


def rebuild_analysis_sample(
    cleaned_source: str | Path | pd.DataFrame,
    output_path: str | Path | None = None,
) -> pd.DataFrame:
    if isinstance(cleaned_source, pd.DataFrame):
        df = cleaned_source.copy()
    else:
        df = read_csv_auto(cleaned_source).copy()

    df = _apply_text_cleaning(df)

    if "price_num" in df.columns:
        df["price_num"] = pd.to_numeric(df["price_num"], errors="coerce")
        price_missing = df["price_num"].isna()
        if price_missing.any():
            df.loc[price_missing, "price_num"] = df.loc[price_missing, PRICE_COLUMN].apply(_parse_price)
    else:
        df["price_num"] = df[PRICE_COLUMN].apply(_parse_price)

    if "sales_num_processed" in df.columns:
        df["sales_num_processed"] = pd.to_numeric(df["sales_num_processed"], errors="coerce")
        sales_missing = df["sales_num_processed"].isna()
        if sales_missing.any():
            df.loc[sales_missing, "sales_num_processed"] = df.loc[sales_missing, SALES_TEXT_COLUMN].apply(_estimate_sales)
    else:
        df["sales_num_processed"] = df[SALES_TEXT_COLUMN].apply(_estimate_sales)

    df["has_zhangqiu"] = df[TITLE_COLUMN].apply(lambda text: 1 if ZHANGQIU_KEYWORD in text else 0)
    df["has_dacong"] = df[TITLE_COLUMN].apply(lambda text: 1 if DACONG_KEYWORD in text else 0)
    df["contains_exact_phrase"] = df[TITLE_COLUMN].apply(
        lambda text: 1 if EXACT_PHRASE in text else 0
    )
    df["is_seed"] = df[TITLE_COLUMN].apply(
        lambda text: 1 if SEED_RELATED_PATTERN.search(text) else 0
    )
    df["is_other_scallion_type"] = df[TITLE_COLUMN].apply(
        lambda text: 1 if OTHER_SCALLION_TYPE_PATTERN.search(text) else 0
    )
    df["is_relevant_title"] = (
        (df["has_zhangqiu"] == 1) & (df["has_dacong"] == 1)
    ).astype(int)
    df["sales_gt_10"] = df["sales_num_processed"].apply(
        lambda value: 1 if pd.notna(value) and value > 10 else 0
    )

    filtered = df[
        (df["is_relevant_title"] == 1)
        & (df["sales_gt_10"] == 1)
        & (df["is_seed"] == 0)
        & (df["is_other_scallion_type"] == 0)
    ].copy()

    filtered = filtered.sort_values(
        by=["sales_num_processed", "price_num"],
        ascending=[False, True],
        na_position="last",
    )

    if output_path is not None:
        write_csv(filtered, output_path)

    return filtered
