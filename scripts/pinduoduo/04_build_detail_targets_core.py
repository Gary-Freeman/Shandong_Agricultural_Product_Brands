from __future__ import annotations

import io
from pathlib import Path

import pandas as pd


DETAIL_TARGET_COLUMNS = [
    "target_id",
    "brand_slug",
    "platform",
    "source_sample",
    "source_row_index",
    "source_session_id",
    "source_screen_index",
    "source_card_index",
    "raw_title",
    "clean_title",
    "raw_price_text",
    "price_value",
    "origin_confidence",
    "exclude_reason",
    "product_form",
    "source_screenshot_path",
    "source_xml_path",
    "source_ocr_path",
    "source_card_bounds",
    "target_status",
    "target_notes",
]


def read_csv_auto(path: str | Path) -> pd.DataFrame:
    csv_path = Path(path)
    raw_bytes = csv_path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
        return pd.read_csv(io.StringIO(text), keep_default_na=False)
    raise UnicodeDecodeError("csv", raw_bytes, 0, len(raw_bytes), "unable to decode CSV")


def _read_optional_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return read_csv_auto(path)


def _value(row: pd.Series, column: str, default: str = "") -> str:
    if column not in row:
        return default
    value = row.get(column, default)
    if value is None or pd.isna(value):
        return default
    return str(value)


def _target_rows(frame: pd.DataFrame, *, brand_slug: str, source_sample: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for index, row in frame.reset_index(drop=True).iterrows():
        rows.append(
            {
                "target_id": f"{brand_slug}_pdd_{source_sample}_{index + 1:06d}",
                "brand_slug": _value(row, "brand_slug", brand_slug) or brand_slug,
                "platform": _value(row, "platform", "pinduoduo") or "pinduoduo",
                "source_sample": source_sample,
                "source_row_index": str(index + 1),
                "source_session_id": _value(row, "session_id"),
                "source_screen_index": _value(row, "screen_index"),
                "source_card_index": _value(row, "card_index"),
                "raw_title": _value(row, "raw_title"),
                "clean_title": _value(row, "clean_title"),
                "raw_price_text": _value(row, "raw_price_text"),
                "price_value": _value(row, "price_value"),
                "origin_confidence": _value(row, "origin_confidence"),
                "exclude_reason": _value(row, "exclude_reason"),
                "product_form": _value(row, "product_form"),
                "source_screenshot_path": _value(row, "screenshot_path"),
                "source_xml_path": _value(row, "xml_path"),
                "source_ocr_path": _value(row, "ocr_path"),
                "source_card_bounds": _value(row, "card_bounds"),
                "target_status": "pending",
                "target_notes": "",
            }
        )
    return rows


def build_detail_targets(*, brand_slug: str, clean_dir: Path, output_path: Path) -> Path:
    clean_dir = Path(clean_dir)
    output_path = Path(output_path)

    review_df = _read_optional_csv(clean_dir / "pinduoduo_review_sample.csv")
    analysis_df = _read_optional_csv(clean_dir / "pinduoduo_analysis_sample.csv")
    rows = [
        *_target_rows(review_df, brand_slug=brand_slug, source_sample="review"),
        *_target_rows(analysis_df, brand_slug=brand_slug, source_sample="analysis"),
    ]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_df = pd.DataFrame(rows, columns=DETAIL_TARGET_COLUMNS)
    output_df.to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path
