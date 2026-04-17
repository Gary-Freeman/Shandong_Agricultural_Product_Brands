from __future__ import annotations

import csv
import io
from pathlib import Path
import re

import pandas as pd


RAW_COLUMNS = [
    "brand_slug",
    "platform",
    "search_keyword",
    "session_id",
    "screen_index",
    "card_index",
    "raw_title",
    "raw_price_text",
    "raw_heat_text",
    "raw_service_text",
    "source_text",
    "title_bounds",
    "card_bounds",
    "screenshot_path",
    "xml_path",
    "ocr_path",
    "capture_time",
    "parser_version",
    "notes",
]

OUTPUT_COLUMNS = RAW_COLUMNS + [
    "clean_title",
    "normalized_title",
    "price_value",
    "normalized_price",
    "dedupe_key",
    "duplicate_count",
    "dedupe_rank",
    "is_duplicate_kept",
    "has_mihoutao",
    "has_qiyiguo",
    "has_mihou_truncated",
    "has_green_heart",
    "has_red_heart",
    "has_biyu",
    "has_xuxiang",
    "has_required_product",
    "has_boshan",
    "has_zibo",
    "has_shandong",
    "has_required_geo",
    "has_fresh_fruit_signal",
    "is_seed_or_growing_material",
    "has_other_origin",
    "is_ocr_noise_or_promo_only",
    "is_relevant_title",
    "exclude_reason",
]

FRESH_FRUIT_PATTERN = re.compile(r"新鲜|鲜果|现摘|当季|果园|产地|绿心|红心|硬果|即食|香甜|脆甜")
SEED_OR_GROWING_PATTERN = re.compile(
    r"树苗|果苗|苗木|猕猴桃苗|桃苗|苗公|苗母|嫁接|带花苞|花苞|带土|带叶|带土带叶|公母|同株|爬藤|当年结果|盆栽"
)
OTHER_ORIGIN_PATTERN = re.compile(
    r"陕西|周至|眉县|蒲江|修文|四川|贵州|泰山|天星|红阳|金艳|海沃德"
)
OCR_NOISE_OR_PROMO_PATTERN = re.compile(
    r"^(?:【?甜爆了】?\s*)?(?:夏日优惠|优惠|小刻寸女|HHN|百果之王|身材好|味道好|无污染|中秋送礼佳品)$"
)

_TITLE_STRIP_PATTERN = re.compile(r"[\s\u3000\[\]【】（）()《》<>{}、。！!？?，,；;:'\"“”‘’/\\_-]+")
_PRICE_WITH_SYMBOL_PATTERN = re.compile(r"(?:券后|券后价|限\d+件)?\s*[¥￥]\s*(\d+(?:\.\d+)?)")
_PRICE_GENERIC_PATTERN = re.compile(r"(\d+(?:\.\d+)?)")


def clean_text(value: object) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except TypeError:
        pass
    text = str(value).replace("\u3000", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def normalize_title(value: object) -> str:
    text = clean_text(value)
    if not text:
        return ""
    text = _TITLE_STRIP_PATTERN.sub("", text)
    text = re.sub(r"[\W_]+", "", text, flags=re.UNICODE)
    return text


def parse_price(value: object) -> float | None:
    text = clean_text(value)
    if not text:
        return None
    match = _PRICE_WITH_SYMBOL_PATTERN.search(text)
    if match:
        return float(match.group(1))
    generic_match = _PRICE_GENERIC_PATTERN.search(text)
    if generic_match:
        return float(generic_match.group(1))
    return None


def read_csv_auto(path: str | Path) -> pd.DataFrame:
    csv_path = Path(path)
    raw_bytes = csv_path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
        return pd.read_csv(io.StringIO(text))
    raise UnicodeDecodeError("csv", raw_bytes, 0, len(raw_bytes), "unable to decode CSV")


def write_csv_strict(df: pd.DataFrame, path: str | Path) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
            df.to_csv(handle, index=False)
    except PermissionError as exc:
        raise PermissionError(
            f"Unable to write {output_path} because it looks locked by Excel/WPS or another process."
        ) from exc
    return output_path


def _ensure_raw_columns(frame: pd.DataFrame) -> pd.DataFrame:
    normalized = frame.copy()
    for column in RAW_COLUMNS:
        if column not in normalized.columns:
            normalized[column] = ""
    return normalized.loc[:, RAW_COLUMNS]


def _as_text(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        return pd.Series([""] * len(frame), index=frame.index, dtype="object")
    return frame[column].map(clean_text)


def _normalized_price_series(frame: pd.DataFrame) -> tuple[pd.Series, pd.Series]:
    numeric = _as_text(frame, "raw_price_text").map(parse_price)

    def _format(value: object) -> str:
        if value is None or pd.isna(value):
            return "missing_price"
        return f"{float(value):g}"

    return numeric, numeric.map(_format)


def _coerce_sort_numeric(series: pd.Series) -> pd.Series:
    values = pd.to_numeric(series, errors="coerce")
    return values.fillna(10**12)


def _coerce_sort_text(series: pd.Series) -> pd.Series:
    return series.fillna("").astype(str)


def _add_diagnostics(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result["clean_title"] = _as_text(result, "raw_title")
    result["normalized_title"] = result["clean_title"].map(normalize_title)

    price_value, normalized_price = _normalized_price_series(result)
    result["price_value"] = price_value
    result["normalized_price"] = normalized_price
    result["dedupe_key"] = result["normalized_title"].fillna("") + "||" + result["normalized_price"].fillna("missing_price")

    title_for_match = result["normalized_title"].fillna("")
    result["has_mihoutao"] = title_for_match.str.contains("猕猴桃", regex=False).astype(int)
    result["has_qiyiguo"] = title_for_match.str.contains("奇异果", regex=False).astype(int)
    result["has_mihou_truncated"] = title_for_match.str.contains("猕猴", regex=False).astype(int)
    result["has_green_heart"] = title_for_match.str.contains("绿心", regex=False).astype(int)
    result["has_red_heart"] = title_for_match.str.contains("红心", regex=False).astype(int)
    result["has_biyu"] = title_for_match.str.contains("碧玉", regex=False).astype(int)
    result["has_xuxiang"] = title_for_match.str.contains("徐香", regex=False).astype(int)

    result["has_required_product"] = (
        result["has_mihoutao"].eq(1)
        | result["has_qiyiguo"].eq(1)
        | result["has_mihou_truncated"].eq(1)
        | result["has_biyu"].eq(1)
    ).astype(int)

    result["has_boshan"] = title_for_match.str.contains("博山", regex=False).astype(int)
    result["has_zibo"] = title_for_match.str.contains("淄博", regex=False).astype(int)
    result["has_shandong"] = title_for_match.str.contains("山东", regex=False).astype(int)
    result["has_required_geo"] = (
        result["has_boshan"].eq(1)
        | result["has_zibo"].eq(1)
        | result["has_shandong"].eq(1)
        | result["has_biyu"].eq(1)
    ).astype(int)

    result["has_fresh_fruit_signal"] = title_for_match.str.contains(FRESH_FRUIT_PATTERN).astype(int)
    result["is_seed_or_growing_material"] = title_for_match.str.contains(SEED_OR_GROWING_PATTERN).astype(int)
    result["has_other_origin"] = title_for_match.str.contains(OTHER_ORIGIN_PATTERN).astype(int)
    result["is_ocr_noise_or_promo_only"] = title_for_match.str.contains(OCR_NOISE_OR_PROMO_PATTERN).astype(int)
    result["is_relevant_title"] = (
        result["has_required_product"].eq(1)
        & result["has_required_geo"].eq(1)
        & result["is_seed_or_growing_material"].eq(0)
        & result["has_other_origin"].eq(0)
        & result["has_xuxiang"].eq(0)
        & result["is_ocr_noise_or_promo_only"].eq(0)
    ).astype(int)

    result["duplicate_count"] = 0
    result["dedupe_rank"] = 0
    result["is_duplicate_kept"] = 0
    result["exclude_reason"] = ""
    return result


def _apply_deduplication(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    for _, group in result.groupby("dedupe_key", sort=False):
        sort_frame = group.assign(
            _has_price_text=_as_text(group, "raw_price_text").ne(""),
            _has_heat_text=_as_text(group, "raw_heat_text").ne(""),
            _has_service_text=_as_text(group, "raw_service_text").ne(""),
            _screen_index_sort=_coerce_sort_numeric(group["screen_index"]),
            _capture_time_sort=_coerce_sort_text(group["capture_time"]),
            _session_id_sort=_coerce_sort_text(group["session_id"]),
            _card_index_sort=_coerce_sort_numeric(group["card_index"]),
        ).sort_values(
            by=[
                "_has_price_text",
                "_has_heat_text",
                "_has_service_text",
                "_screen_index_sort",
                "_capture_time_sort",
                "_session_id_sort",
                "_card_index_sort",
            ],
            ascending=[False, False, False, True, True, True, True],
            kind="mergesort",
        )

        ordered_index = list(sort_frame.index)
        count = len(ordered_index)
        for rank, index in enumerate(ordered_index, start=1):
            result.at[index, "duplicate_count"] = count
            result.at[index, "dedupe_rank"] = rank
            result.at[index, "is_duplicate_kept"] = 1 if rank == 1 else 0
    return result


def _apply_exclusion_reason(frame: pd.DataFrame) -> pd.DataFrame:
    result = frame.copy()
    result["exclude_reason"] = ""
    result.loc[
        result["is_relevant_title"].eq(0) & result["is_seed_or_growing_material"].eq(1),
        "exclude_reason",
    ] = "seed_or_growing_material"
    result.loc[
        result["exclude_reason"].eq("") & result["is_relevant_title"].eq(0) & result["has_xuxiang"].eq(1),
        "exclude_reason",
    ] = "xuxiang_variety"
    result.loc[
        result["exclude_reason"].eq("") & result["is_relevant_title"].eq(0) & result["has_other_origin"].eq(1),
        "exclude_reason",
    ] = "other_origin"
    result.loc[
        result["exclude_reason"].eq("") & result["is_relevant_title"].eq(0) & result["is_ocr_noise_or_promo_only"].eq(1),
        "exclude_reason",
    ] = "ocr_noise_or_promo_only"
    result.loc[
        result["exclude_reason"].eq("") & result["is_relevant_title"].eq(0) & result["has_required_product"].eq(0),
        "exclude_reason",
    ] = "missing_required_product_keyword"
    result.loc[
        result["exclude_reason"].eq("") & result["is_relevant_title"].eq(0) & result["has_required_geo"].eq(0),
        "exclude_reason",
    ] = "missing_required_geo_keyword"
    result.loc[result["exclude_reason"].eq("") & result["is_duplicate_kept"].eq(0), "exclude_reason"] = "duplicate"
    return result


def _prepare_source(source: str | Path | pd.DataFrame) -> pd.DataFrame:
    if isinstance(source, pd.DataFrame):
        frame = source.copy()
    else:
        frame = read_csv_auto(source)
    return _ensure_raw_columns(frame)


def _output_dir_for_source(source: str | Path | pd.DataFrame, output_dir: str | Path | None) -> Path:
    if output_dir is not None:
        return Path(output_dir)
    if isinstance(source, (str, Path)):
        return Path(source).resolve().parent
    return Path(".")


def build_clean_outputs(
    source: str | Path | pd.DataFrame,
    output_dir: str | Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    frame = _prepare_source(source)
    frame = _add_diagnostics(frame)
    frame = _apply_deduplication(frame)
    frame = _apply_exclusion_reason(frame)

    output_columns = [column for column in OUTPUT_COLUMNS if column in frame.columns]
    full_df = frame.loc[:, output_columns].copy()
    analysis_df = full_df.loc[full_df["is_relevant_title"].eq(1) & full_df["is_duplicate_kept"].eq(1)].copy()
    exclusion_df = full_df.loc[full_df["exclude_reason"].astype(str).ne("")].copy()
    review_df = full_df.loc[
        full_df["is_relevant_title"].eq(0)
        & full_df["is_duplicate_kept"].eq(1)
        & full_df["is_seed_or_growing_material"].eq(0)
        & full_df["has_other_origin"].eq(0)
        & full_df["is_ocr_noise_or_promo_only"].eq(0)
        & (
            full_df["has_required_product"].eq(1)
            | full_df["has_required_geo"].eq(1)
            | full_df["has_fresh_fruit_signal"].eq(1)
        )
    ].copy()

    out_dir = _output_dir_for_source(source, output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    write_csv_strict(full_df, out_dir / "pinduoduo_cleaned_full.csv")
    write_csv_strict(analysis_df, out_dir / "pinduoduo_analysis_sample.csv")
    write_csv_strict(exclusion_df, out_dir / "pinduoduo_exclusion_sample.csv")
    write_csv_strict(review_df, out_dir / "pinduoduo_review_sample.csv")
    return full_df, analysis_df, exclusion_df
