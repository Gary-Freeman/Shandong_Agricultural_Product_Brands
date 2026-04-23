from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Pattern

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

TITLE_COLUMN = "产品名称"
PRICE_COLUMN = "产品价格"
PAYMENT_COLUMN = "付款人数"
ITEM_ID_COLUMN = "商品id"
ITEM_URL_COLUMN = "商品链接"

GENERIC_KEYWORD_A_FLAG = "has_keyword_a"
GENERIC_KEYWORD_B_FLAG = "has_keyword_b"
GENERIC_SALES_FLAG = "sales_gt_min"

DEFAULT_SEED_RELATED_PATTERN = re.compile(
    r"种子|种苗|种籽|葱苗|苗子|葱根|葱秧|育苗|带根|根苗|菜籽|籽种"
)
DEFAULT_OTHER_SCALLION_TYPE_PATTERN = re.compile(
    r"鸡腿葱|羊角葱|小香葱|沙葱"
)


@dataclass(frozen=True)
class CleanerConfig:
    """Configuration for one brand-specific listing cleaner.

    Future brand scripts usually only need to change these fields:
    - ``keyword_a`` / ``keyword_b``: the two hard title keywords that must
      appear together for a listing to count as the brand's core product.
      For example, a regional public brand often needs one region word and one
      product-type word.
    - ``exact_phrase``: an optional stricter phrase for an additional label.
      This is useful when you want to study exact phrase penetration without
      making the whole filter overly strict.
    - ``keyword_a_alias`` / ``keyword_b_alias`` / ``sales_flag_alias``:
      optional legacy-friendly column names that help a single-brand study keep
      intuitive labels such as ``has_zhangqiu`` or ``sales_gt_10``.
    - ``seed_related_pattern`` / ``other_scallion_type_pattern``:
      exclusion rules for nursery items or adjacent varieties when keyword
      search brings back obvious noise.
    - ``exclude_seed_from_sample`` / ``exclude_other_scallion_type_from_sample``:
      whether those labeled rows should be removed from the analysis sample.
      Keep the defaults for strict core-product analysis; set them to ``False``
      when you want a broader legacy-style sample and will handle the labels
      later in the study layer.
    """

    keyword_a: str
    keyword_b: str
    exact_phrase: str = ""
    min_sales: int = 10
    keyword_a_alias: str | None = None
    keyword_b_alias: str | None = None
    sales_flag_alias: str | None = None
    seed_related_pattern: Pattern[str] = DEFAULT_SEED_RELATED_PATTERN
    other_scallion_type_pattern: Pattern[str] = DEFAULT_OTHER_SCALLION_TYPE_PATTERN
    exclude_seed_from_sample: bool = True
    exclude_other_scallion_type_from_sample: bool = True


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
    item_id_text = clean_text(item_id)
    if item_id_text and item_id_text.lower() != "nan":
        if re.fullmatch(r"\d+\.0", item_id_text):
            item_id_text = item_id_text[:-2]
        return item_id_text

    item_url_text = clean_text(item_url)
    matched = re.search(r"[?&]id=(\d+)", item_url_text)
    return matched.group(1) if matched else ""


def estimate_sales(payment_text: object) -> int | None:
    """Estimate sales with the same midpoint logic used by the legacy script."""

    text = clean_text(payment_text)
    if not text:
        return None

    wan_match = re.search(r"(\d+(?:\.\d+)?)\s*万\s*\+?\s*人付款", text)
    if wan_match:
        number_text = wan_match.group(1)
        if "." in number_text:
            integer_part, decimal_part = number_text.split(".", 1)
            decimal_places = len(decimal_part)
            step = 10 ** max(0, 4 - decimal_places)
            base = int(integer_part) * 10000 + int(decimal_part) * step
            return base + step // 2
        return int(number_text) * 10000 + 5000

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


def write_csv_strict(df: pd.DataFrame, path: str | Path) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        df.to_csv(output_path, index=False, encoding="utf-8-sig")
    except PermissionError as exc:
        raise PermissionError(
            f"Unable to overwrite {output_path}. Close the CSV in Excel/WPS and run again."
        ) from exc
    return output_path


def _ensure_columns(df: pd.DataFrame) -> pd.DataFrame:
    for column in EXPECTED_COLUMNS:
        if column not in df.columns:
            df[column] = ""
    return df


def _clean_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    for column in TEXT_COLUMNS:
        df[column] = df[column].apply(clean_text)
    return df


def _parse_price(value: object) -> float | None:
    text = clean_text(value)
    if not text:
        return None
    matched = re.search(r"(\d+(?:\.\d+)?)", text.replace(",", ""))
    return float(matched.group(1)) if matched else None


def _add_keyword_aliases(df: pd.DataFrame, config: CleanerConfig) -> pd.DataFrame:
    if config.keyword_a_alias and config.keyword_a_alias != GENERIC_KEYWORD_A_FLAG:
        df[config.keyword_a_alias] = df[GENERIC_KEYWORD_A_FLAG]
    if config.keyword_b_alias and config.keyword_b_alias != GENERIC_KEYWORD_B_FLAG:
        df[config.keyword_b_alias] = df[GENERIC_KEYWORD_B_FLAG]
    if config.sales_flag_alias and config.sales_flag_alias != GENERIC_SALES_FLAG:
        df[config.sales_flag_alias] = df[GENERIC_SALES_FLAG]
    return df


def _build_analysis_flags(df: pd.DataFrame, config: CleanerConfig) -> pd.DataFrame:
    df[GENERIC_KEYWORD_A_FLAG] = df[TITLE_COLUMN].apply(
        lambda value: 1 if config.keyword_a in value else 0
    )
    df[GENERIC_KEYWORD_B_FLAG] = df[TITLE_COLUMN].apply(
        lambda value: 1 if config.keyword_b in value else 0
    )
    df["contains_exact_phrase"] = df[TITLE_COLUMN].apply(
        lambda value: 1 if config.exact_phrase and config.exact_phrase in value else 0
    )
    df["is_relevant_title"] = (
        (df[GENERIC_KEYWORD_A_FLAG] == 1) & (df[GENERIC_KEYWORD_B_FLAG] == 1)
    ).astype(int)
    df["is_seed"] = df[TITLE_COLUMN].apply(
        lambda value: 1 if config.seed_related_pattern.search(value) else 0
    )
    df["is_other_scallion_type"] = df[TITLE_COLUMN].apply(
        lambda value: 1 if config.other_scallion_type_pattern.search(value) else 0
    )
    df[GENERIC_SALES_FLAG] = df["sales_num_processed"].apply(
        lambda value: 1 if pd.notna(value) and value > config.min_sales else 0
    )
    return _add_keyword_aliases(df, config)


def build_clean_outputs(
    source: str | Path | pd.DataFrame,
    config: CleanerConfig,
    output_dir: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if isinstance(source, pd.DataFrame):
        df = source.copy()
    else:
        df = read_csv_auto(source).copy()

    df = _ensure_columns(df)
    df = _clean_text_columns(df)
    df = df[df[TITLE_COLUMN] != ""].copy()

    df["item_key"] = df.apply(
        lambda row: normalize_item_id(row.get(ITEM_ID_COLUMN), row.get(ITEM_URL_COLUMN)),
        axis=1,
    )
    df["fallback_key"] = (
        df[TITLE_COLUMN].fillna("")
        + "||"
        + df["店铺名称"].fillna("")
        + "||"
        + df[PRICE_COLUMN].fillna("")
    )

    has_item_key = df["item_key"] != ""
    df_with_id = df[has_item_key].drop_duplicates(subset=["item_key"], keep="first").copy()
    df_without_id = df[~has_item_key].drop_duplicates(
        subset=["fallback_key"], keep="first"
    ).copy()
    df = pd.concat([df_with_id, df_without_id], ignore_index=True)

    df["price_num"] = df[PRICE_COLUMN].apply(_parse_price)
    df["sales_num_processed"] = df[PAYMENT_COLUMN].apply(estimate_sales)

    df = _build_analysis_flags(df, config)

    df = df.sort_values(
        by=["sales_num_processed", "price_num"],
        ascending=[False, True],
        na_position="last",
    ).reset_index(drop=True)

    sample_filter = (df[GENERIC_SALES_FLAG] == 1) & (df["is_relevant_title"] == 1)
    if config.exclude_seed_from_sample:
        sample_filter = sample_filter & (df["is_seed"] == 0)
    if config.exclude_other_scallion_type_from_sample:
        sample_filter = sample_filter & (df["is_other_scallion_type"] == 0)

    analysis_df = df[sample_filter].copy()
    analysis_df = analysis_df.sort_values(
        by=["sales_num_processed", "price_num"],
        ascending=[False, True],
        na_position="last",
    ).reset_index(drop=True)

    if output_dir is not None:
        output_root = Path(output_dir)
        write_csv_strict(df, output_root / "taobao_cleaned_full.csv")
        write_csv_strict(analysis_df, output_root / "taobao_analysis_sample.csv")

    return df, analysis_df
