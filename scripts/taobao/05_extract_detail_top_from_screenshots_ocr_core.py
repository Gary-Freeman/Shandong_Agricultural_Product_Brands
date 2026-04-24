from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Iterable


PARSER_VERSION = "taobao_detail_top_ocr_v1"
PLATFORM = "taobao"
DETAIL_PAGE_TYPE = "detail"

OCR_BLOCK_COLUMNS = [
    "source_session_id",
    "sample_group",
    "page_type",
    "capture_index",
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

DETAIL_TOP_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "screenshot_file",
    "screenshot_path",
    "ocr_path",
    "raw_title",
    "raw_shop_platform_badge",
    "raw_price_text",
    "raw_subsidy_text",
    "raw_sales_text",
    "raw_delivery_text",
    "raw_sku_options_text",
    "raw_sku_option_count_text",
    "raw_shop_name",
    "raw_shop_fans_text",
    "raw_shop_score_text",
    "raw_shop_product_quality_text",
    "raw_shop_logistics_speed_text",
    "raw_shop_service_score_text",
    "raw_shop_service_guarantee_text",
    "raw_service_text",
    "top_source_text",
    "parser_version",
    "notes",
]


@dataclass(frozen=True, slots=True)
class OcrBlock:
    source_session_id: str
    sample_group: str
    page_type: str
    capture_index: str
    block_index: int
    text: str
    confidence: float
    left: int
    top: int
    right: int
    bottom: int
    screenshot_path: str

    @property
    def bounds(self) -> str:
        return f"[{self.left},{self.top}][{self.right},{self.bottom}]"

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

    @property
    def center_y(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass(frozen=True, slots=True)
class ScreenshotManifestRecord:
    sample_group: str
    page_type: str
    capture_index: str
    file_name: str
    relative_path: str
    brand_slug: str
    brand_name: str
    platform: str
    source_batch: str


@dataclass(frozen=True, slots=True)
class OcrOutputPaths:
    blocks_csv: Path
    detail_csv: Path
    metadata_json: Path


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def ocr_result_to_blocks(
    *,
    source_session_id: str,
    sample_group: str,
    page_type: str,
    capture_index: str,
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
        clean = clean_text(str(text))
        if not clean:
            continue
        blocks.append(
            OcrBlock(
                source_session_id=source_session_id,
                sample_group=sample_group,
                page_type=page_type,
                capture_index=capture_index,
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


def read_detail_manifest_records(manifest_path: Path) -> list[ScreenshotManifestRecord]:
    manifest_path = Path(manifest_path)
    records: list[ScreenshotManifestRecord] = []
    with manifest_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if clean_text(row.get("page_type", "")).lower() != DETAIL_PAGE_TYPE:
                continue
            records.append(
                ScreenshotManifestRecord(
                    sample_group=clean_text(row["sample_group"]),
                    page_type=clean_text(row["page_type"]).lower(),
                    capture_index=clean_text(row["capture_index"]),
                    file_name=clean_text(row["file_name"]),
                    relative_path=clean_text(row["relative_path"]),
                    brand_slug=clean_text(row["brand_slug"]),
                    brand_name=clean_text(row["brand_name"]),
                    platform=clean_text(row["platform"]),
                    source_batch=clean_text(row["source_batch"]),
                )
            )
    records.sort(key=lambda record: (record.sample_group, record.capture_index, record.file_name))
    return records
