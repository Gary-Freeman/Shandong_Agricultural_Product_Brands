from __future__ import annotations

import csv
from pathlib import Path
import re


COMMENT_MASTER_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "comment_id",
    "detail_title_text",
    "detail_shop_name",
    "comment_text",
    "comment_time_text",
    "sku_text",
    "seller_reply_text",
    "screenshot_path",
    "ocr_path",
]

DETAIL_EVIDENCE_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "title_text",
    "shop_name",
    "origin_text",
    "service_text",
    "price_text",
    "screenshot_path",
    "ocr_path",
]

BRAND_RESEARCH_SAMPLE_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "comment_row_count",
    "detail_row_count",
    "sample_group_count",
]


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def read_csv_rows(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return []
        reader.fieldnames = [clean_text(field) for field in reader.fieldnames]
        rows: list[dict[str, str]] = []
        for row in reader:
            rows.append({clean_text(key): clean_text(value) for key, value in row.items() if key is not None})
        return rows


def write_csv_rows(path: str | Path, fieldnames: list[str], rows: list[dict[str, str]]) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})
    return output_path


def build_comment_master_rows(comment_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    output: list[dict[str, str]] = []
    for row in comment_rows:
        text = clean_text(row.get("raw_comment_text", ""))
        if not text:
            continue
        output.append(
            {
                "brand_slug": clean_text(row.get("brand_slug", "")),
                "brand_name": clean_text(row.get("brand_name", "")),
                "platform": clean_text(row.get("platform", "")),
                "source_session_id": clean_text(row.get("source_session_id", "")),
                "sample_group": clean_text(row.get("sample_group", "")),
                "comment_id": clean_text(row.get("comment_id", "")),
                "detail_title_text": clean_text(row.get("detail_title_text", "")),
                "detail_shop_name": clean_text(row.get("detail_shop_name", "")),
                "comment_text": text,
                "comment_time_text": clean_text(row.get("raw_comment_time_text", "")),
                "sku_text": clean_text(row.get("raw_sku_text", "")),
                "seller_reply_text": clean_text(row.get("raw_seller_reply_text", "")),
                "screenshot_path": clean_text(row.get("screenshot_path", "")),
                "ocr_path": clean_text(row.get("ocr_path", "")),
            }
        )
    return output


def build_detail_evidence_rows(detail_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        {
            "brand_slug": clean_text(row.get("brand_slug", "")),
            "brand_name": clean_text(row.get("brand_name", "")),
            "platform": clean_text(row.get("platform", "")),
            "source_session_id": clean_text(row.get("source_session_id", "")),
            "sample_group": clean_text(row.get("sample_group", "")),
            "title_text": clean_text(row.get("raw_title", "")),
            "shop_name": clean_text(row.get("raw_shop_name", "")),
            "origin_text": clean_text(row.get("raw_delivery_text", "")),
            "service_text": clean_text(row.get("raw_service_text", "")),
            "price_text": clean_text(row.get("raw_price_text", "")),
            "screenshot_path": clean_text(row.get("screenshot_path", "")),
            "ocr_path": clean_text(row.get("ocr_path", "")),
        }
        for row in detail_rows
    ]


def build_brand_research_sample_rows(
    *,
    comment_master_rows: list[dict[str, str]],
    detail_evidence_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    if not comment_master_rows:
        return []
    first = comment_master_rows[0]
    sample_groups = {row["sample_group"] for row in comment_master_rows if row.get("sample_group")}
    return [
        {
            "brand_slug": first["brand_slug"],
            "brand_name": first["brand_name"],
            "platform": first["platform"],
            "source_session_id": first["source_session_id"],
            "comment_row_count": str(len(comment_master_rows)),
            "detail_row_count": str(len(detail_evidence_rows)),
            "sample_group_count": str(len(sample_groups)),
        }
    ]


def build_research_tables(
    *,
    comment_csv: str | Path,
    detail_csv: str | Path,
    output_root: str | Path,
) -> dict[str, Path]:
    comment_rows = read_csv_rows(comment_csv)
    detail_rows = read_csv_rows(detail_csv)
    comment_master_rows = build_comment_master_rows(comment_rows)
    detail_evidence_rows = build_detail_evidence_rows(detail_rows)
    brand_research_sample_rows = build_brand_research_sample_rows(
        comment_master_rows=comment_master_rows,
        detail_evidence_rows=detail_evidence_rows,
    )

    root = Path(output_root)
    comment_master_csv = write_csv_rows(
        root / "comment_master" / "taobao_comment_master.csv",
        COMMENT_MASTER_COLUMNS,
        comment_master_rows,
    )
    detail_evidence_csv = write_csv_rows(
        root / "detail_evidence" / "taobao_detail_evidence.csv",
        DETAIL_EVIDENCE_COLUMNS,
        detail_evidence_rows,
    )
    brand_research_sample_csv = write_csv_rows(
        root / "delivery" / "brand_research_sample.csv",
        BRAND_RESEARCH_SAMPLE_COLUMNS,
        brand_research_sample_rows,
    )
    return {
        "comment_master_csv": comment_master_csv,
        "detail_evidence_csv": detail_evidence_csv,
        "brand_research_sample_csv": brand_research_sample_csv,
    }
