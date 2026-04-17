from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build Taobao comment crawl targets from cleaned listings."
    )
    parser.add_argument("--input", required=True, help="Path to a cleaned listing CSV.")
    parser.add_argument("--output", required=True, help="Path to the target CSV.")
    parser.add_argument(
        "--brand-name",
        default="",
        help="Optional explicit brand name. Defaults to the cleaned CSV keyword column.",
    )
    return parser.parse_args()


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


def get_series(df: pd.DataFrame, column: str, default: object = "") -> pd.Series:
    if column in df.columns:
        return df[column]
    return pd.Series([default] * len(df), index=df.index)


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

    matched = re.search(r"[?&]id=(\d+)", clean_text(item_url))
    return matched.group(1) if matched else ""


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def main() -> None:
    args = parse_args()
    input_path = Path(args.input)
    output_path = Path(args.output)

    df = read_csv_auto(input_path).copy()
    if "item_key" not in df.columns:
        df["item_key"] = df.apply(
            lambda row: normalize_item_id(row.get("商品id"), row.get("商品链接")),
            axis=1,
        )

    df["brand_name"] = args.brand_name or get_series(df, "关键词", "")
    df["brand_name"] = df["brand_name"].apply(clean_text)
    df["product_id"] = df["item_key"].apply(clean_text)
    df["product_id"] = df.apply(
        lambda row: row["product_id"] or normalize_item_id(row.get("商品id"), row.get("商品链接")),
        axis=1,
    )
    df["product_url"] = get_series(df, "商品链接", "").astype(str).apply(clean_text)
    df["product_title"] = get_series(df, "产品名称", "").astype(str).apply(clean_text)
    df["shop_name"] = get_series(df, "店铺名称", "").astype(str).apply(clean_text)
    df["payment_text"] = get_series(df, "付款人数", "").astype(str).apply(clean_text)
    df["sales_num_processed"] = get_series(df, "sales_num_processed", None)
    df["capture_time"] = get_series(df, "当前时间", "").astype(str).apply(clean_text)
    df["current_page_url"] = get_series(df, "当前页面网址", "").astype(str).apply(clean_text)
    df["platform"] = "taobao"
    df["target_type"] = "comment"
    df["source_file"] = input_path.name

    targets = df[
        [
            "brand_name",
            "platform",
            "target_type",
            "product_id",
            "product_url",
            "product_title",
            "shop_name",
            "payment_text",
            "sales_num_processed",
            "capture_time",
            "current_page_url",
            "source_file",
        ]
    ].copy()

    targets = targets[
        (targets["product_id"] != "") & (targets["product_url"] != "")
    ].drop_duplicates(subset=["product_id"], keep="first")

    if "sales_num_processed" in targets.columns:
        targets = targets.sort_values(
            by=["sales_num_processed", "product_id"],
            ascending=[False, True],
            na_position="last",
        )
    else:
        targets = targets.sort_values(by=["product_id"], ascending=[True])

    write_csv(targets, output_path)
    print(f"Comment targets written: {len(targets)}")
    print(f"Output: {output_path}")


if __name__ == "__main__":
    main()
