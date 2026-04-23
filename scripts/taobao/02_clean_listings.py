from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd


EXPECTED_COLUMNS = [
    "关键词",
    "店铺名称",
    "店铺链接",
    "地理位置",
    "产品名称",
    "产品价格",
    "付款人数",
    "图片地址",
    "商品链接",
    "商品id",
    "当前页面网址",
    "当前时间",
    "页码",
]

TEXT_COLUMNS = [
    "关键词",
    "店铺名称",
    "店铺链接",
    "地理位置",
    "产品名称",
    "产品价格",
    "付款人数",
    "图片地址",
    "商品链接",
    "当前页面网址",
    "当前时间",
]

SEED_RELATED_PATTERN = re.compile(r"种子|种苗|葱苗|蒜苗|苗子|带根")
OTHER_SCALLION_TYPE_PATTERN = re.compile(r"鸡腿葱|羊角葱|毛葱|小香葱")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Clean Taobao listing exports.")
    parser.add_argument("--input", required=True, help="Path to the raw CSV export.")
    parser.add_argument(
        "--output-dir",
        required=True,
        help="Directory where cleaned CSV files will be written.",
    )
    parser.add_argument("--keyword-a", required=True, help="First title keyword.")
    parser.add_argument("--keyword-b", required=True, help="Second title keyword.")
    parser.add_argument(
        "--exact-phrase",
        default="",
        help="Optional exact phrase used for a dedicated title flag.",
    )
    parser.add_argument(
        "--min-sales",
        type=int,
        default=10,
        help="Minimum estimated sales threshold for the analysis sample.",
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


def clean_text(value: object) -> str:
    if pd.isna(value):
        return ""
    cleaned = str(value).replace("\u3000", " ").replace("\xa0", " ")
    return re.sub(r"\s+", " ", cleaned).strip()


def normalize_item_id(item_id: object, item_url: object) -> str:
    if pd.notna(item_id):
        normalized = clean_text(item_id)
        if normalized and normalized.lower() != "nan":
            if re.fullmatch(r"\d+\.0", normalized):
                normalized = normalized[:-2]
            return normalized

    item_url_text = clean_text(item_url)
    matched = re.search(r"[?&]id=(\d+)", item_url_text)
    return matched.group(1) if matched else ""


def estimate_sales(payment_text: object) -> int | None:
    text = clean_text(payment_text)
    if not text:
        return None

    wan_match = re.search(r"(\d+(?:\.\d+)?)\s*万\+?\s*人付款", text)
    if wan_match:
        wan_text = wan_match.group(1)
        if "." in wan_text:
            integer_part, decimal_part = wan_text.split(".", 1)
            decimal_places = len(decimal_part)
            step = 10 ** max(0, 4 - decimal_places)
            base = int(integer_part) * 10000 + int(decimal_part) * step
            return base + step // 2
        return int(wan_text) * 10000 + 5000

    plus_match = re.search(r"(\d+)\+\s*人付款", text)
    if plus_match:
        value = int(plus_match.group(1))
        if value <= 100:
            return value
        if value <= 1000:
            return value + 50
        if value <= 10000:
            return value + 100
        return value

    exact_match = re.search(r"(\d+)\s*人付款", text)
    if exact_match:
        return int(exact_match.group(1))

    return None


def has_pattern(text: object, pattern: re.Pattern[str]) -> int:
    return 1 if pattern.search(clean_text(text)) else 0


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def build_analysis_flags(
    df: pd.DataFrame,
    keyword_a: str,
    keyword_b: str,
    exact_phrase: str,
    min_sales: int,
) -> pd.DataFrame:
    df["has_keyword_a"] = df["产品名称"].apply(lambda value: 1 if keyword_a in value else 0)
    df["has_keyword_b"] = df["产品名称"].apply(lambda value: 1 if keyword_b in value else 0)
    df["contains_exact_phrase"] = df["产品名称"].apply(
        lambda value: 1 if exact_phrase and exact_phrase in value else 0
    )
    df["is_relevant_title"] = (
        (df["has_keyword_a"] == 1) & (df["has_keyword_b"] == 1)
    ).astype(int)
    df["is_seed"] = df["产品名称"].apply(
        lambda value: has_pattern(value, SEED_RELATED_PATTERN)
    )
    df["is_other_scallion_type"] = df["产品名称"].apply(
        lambda value: has_pattern(value, OTHER_SCALLION_TYPE_PATTERN)
    )
    df["sales_gt_min"] = df["sales_num_processed"].apply(
        lambda value: 1 if pd.notna(value) and value > min_sales else 0
    )
    return df


def main() -> None:
    args = parse_args()
    input_path = Path(args.input)
    output_dir = Path(args.output_dir)

    df = read_csv_auto(input_path).copy()

    for column in EXPECTED_COLUMNS:
        if column not in df.columns:
            df[column] = ""

    for column in TEXT_COLUMNS:
        df[column] = df[column].apply(clean_text)

    df = df[df["产品名称"] != ""].copy()

    df["item_key"] = df.apply(
        lambda row: normalize_item_id(row.get("商品id"), row.get("商品链接")),
        axis=1,
    )
    df["fallback_key"] = (
        df["产品名称"].fillna("")
        + "||"
        + df["店铺名称"].fillna("")
        + "||"
        + df["产品价格"].fillna("")
    )

    has_item_key = df["item_key"] != ""
    df_with_id = df[has_item_key].drop_duplicates(subset=["item_key"], keep="first")
    df_without_id = df[~has_item_key].drop_duplicates(
        subset=["fallback_key"],
        keep="first",
    )
    df = pd.concat([df_with_id, df_without_id], ignore_index=True)

    df["price_num"] = (
        df["产品价格"]
        .str.replace("¥", "", regex=False)
        .str.replace("￥", "", regex=False)
        .str.replace("元", "", regex=False)
        .str.replace(",", "", regex=False)
    )
    df["price_num"] = pd.to_numeric(df["price_num"], errors="coerce")
    df["sales_num_processed"] = df["付款人数"].apply(estimate_sales)

    df = build_analysis_flags(
        df=df,
        keyword_a=args.keyword_a,
        keyword_b=args.keyword_b,
        exact_phrase=args.exact_phrase,
        min_sales=args.min_sales,
    )

    analysis_df = df[
        (df["sales_gt_min"] == 1) & (df["is_relevant_title"] == 1)
    ].copy()

    df = df.sort_values(
        by=["sales_num_processed", "price_num"],
        ascending=[False, True],
        na_position="last",
    )
    analysis_df = analysis_df.sort_values(
        by=["sales_num_processed", "price_num"],
        ascending=[False, True],
        na_position="last",
    )

    full_output_path = output_dir / "taobao_cleaned_full.csv"
    sample_output_path = output_dir / "taobao_analysis_sample.csv"
    write_csv(df, full_output_path)
    write_csv(analysis_df, sample_output_path)

    print(f"Raw records: {len(read_csv_auto(input_path))}")
    print(f"Deduplicated records: {len(df)}")
    print(f"Analysis sample records: {len(analysis_df)}")
    print(f"Full output: {full_output_path}")
    print(f"Sample output: {sample_output_path}")


if __name__ == "__main__":
    main()
