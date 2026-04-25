from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import re
from typing import Iterable


PLATFORM = "taobao"
PAGE_TYPE_DETAIL = "detail"
PAGE_TYPE_COMMENT = "comment"
PAGE_TYPE_UNKNOWN = "unknown"
SCREEN_FORM_LONG = "long"
SCREEN_FORM_SHORT = "short"
LONG_SCREENSHOT_PROBE_HEIGHT = 2400

MANIFEST_COLUMNS = [
    "sample_group",
    "page_type",
    "capture_index",
    "file_name",
    "relative_path",
    "brand_slug",
    "brand_name",
    "platform",
    "capture_method",
    "source_batch",
    "notes",
    "source_timestamp",
    "screen_form",
    "page_index_within_group",
    "raw_source_file",
    "page_role_phase",
]

TIMESTAMP_RE = re.compile(
    r"Screenshot_(\d{4})-(\d{2})-(\d{2})-(\d{2})-(\d{2})-(\d{2})-(\d{2})"
)
DETAIL_MARKERS = (
    "券后",
    "已售",
    "销量",
    "规格",
    "进店",
    "快递",
    "粉丝",
    "店",
    "宝贝",
    "详情",
    "推荐",
    "退货宝",
    "极速退款",
    "共",
    "款",
)
COMMENT_MARKERS = (
    "超赞",
    "一般",
    "糟糕",
)
COMMENT_ACTION_MARKERS = (
    "点赞",
    "点踩",
    "分享",
    "评论",
)
PURCHASE_MARKERS = (
    "已购",
)
RELATIVE_TIME_RE = re.compile(r"(?:\d+\s*(?:周|个月|月|天|年)前)")


@dataclass(frozen=True, slots=True)
class ClassifiedScreenshot:
    source_path: Path
    source_file: str
    source_timestamp: datetime | None
    screen_form: str
    page_type: str
    image_width: int
    image_height: int


@dataclass(frozen=True, slots=True)
class SessionOutputPaths:
    manifest_csv: Path
    metadata_json: Path


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def classify_screen_form(image_height: int, *, long_screenshot_threshold: int = 5000) -> str:
    return SCREEN_FORM_LONG if int(image_height) >= int(long_screenshot_threshold) else SCREEN_FORM_SHORT


def parse_source_timestamp(file_name: str) -> datetime | None:
    match = TIMESTAMP_RE.search(file_name)
    if not match:
        return None
    year, month, day, hour, minute, second, centisecond = [int(part) for part in match.groups()]
    microsecond = centisecond * 10_000
    return datetime(year, month, day, hour, minute, second, microsecond)


def classify_page_type(texts: Iterable[str]) -> str:
    normalized = [clean_text(text) for text in texts if clean_text(text)]
    has_rating = any(any(marker in text for marker in COMMENT_MARKERS) for text in normalized)
    has_purchased = any(any(marker in text for marker in PURCHASE_MARKERS) for text in normalized)
    has_relative_time = any(RELATIVE_TIME_RE.search(text) for text in normalized)
    has_action_bar = sum(any(marker in text for marker in COMMENT_ACTION_MARKERS) for text in normalized) >= 2

    if (has_rating and has_purchased) or (has_rating and has_relative_time) or (has_purchased and has_relative_time):
        return PAGE_TYPE_COMMENT
    if has_rating and has_action_bar:
        return PAGE_TYPE_COMMENT
    return PAGE_TYPE_DETAIL


def classification_probe_box(*, image_width: int, image_height: int, screen_form: str) -> tuple[int, int, int, int]:
    if screen_form == SCREEN_FORM_LONG:
        return (0, 0, int(image_width), min(int(image_height), LONG_SCREENSHOT_PROBE_HEIGHT))
    return (0, 0, int(image_width), int(image_height))


def sort_classified_screenshots(records: Iterable[ClassifiedScreenshot]) -> list[ClassifiedScreenshot]:
    return sorted(
        list(records),
        key=lambda record: (
            record.source_timestamp or datetime.max,
            record.source_file,
        ),
    )


def _phase_label(page_type: str, current_phase: str) -> str:
    if page_type == PAGE_TYPE_DETAIL:
        return "detail_phase"
    if page_type == PAGE_TYPE_COMMENT:
        return "comment_phase"
    if current_phase == "detail_phase":
        return "detail_phase"
    if current_phase == "comment_phase":
        return "comment_phase"
    return "unknown_phase"


def build_manifest_rows(
    records: Iterable[ClassifiedScreenshot],
    *,
    brand_slug: str,
    brand_name: str,
    platform: str,
    source_batch: str,
    capture_method: str = "manual_screenshot",
) -> tuple[list[dict[str, str]], dict[str, object]]:
    ordered = sort_classified_screenshots(records)
    manifest_rows: list[dict[str, str]] = []
    anomalies: list[str] = []
    current_group = 0
    current_phase = ""
    page_index = 0
    detail_index = 0
    comment_index = 0
    unknown_index = 0

    for record in ordered:
        page_type = record.page_type
        if page_type == PAGE_TYPE_DETAIL:
            if current_group == 0 or current_phase == "comment_phase":
                current_group += 1
                page_index = 0
                detail_index = 0
                comment_index = 0
                unknown_index = 0
            current_phase = "detail_phase"
            detail_index += 1
            capture_index = detail_index
        elif page_type == PAGE_TYPE_COMMENT:
            if current_group == 0:
                current_group = 1
                page_index = 0
                detail_index = 0
                comment_index = 0
                unknown_index = 0
                anomalies.append(f"{record.source_file}:comment_before_detail")
            current_phase = "comment_phase"
            comment_index += 1
            capture_index = comment_index
        else:
            if current_group == 0:
                current_group = 1
                page_index = 0
                detail_index = 0
                comment_index = 0
                unknown_index = 0
                anomalies.append(f"{record.source_file}:unknown_before_group")
            unknown_index += 1
            capture_index = unknown_index
            anomalies.append(f"{record.source_file}:unknown_page_type")

        page_index += 1
        sample_group = f"{current_group:02d}"
        capture_index_text = f"{capture_index:02d}"
        page_index_text = f"{page_index:02d}"
        normalized_page_type = page_type if page_type in {PAGE_TYPE_DETAIL, PAGE_TYPE_COMMENT} else PAGE_TYPE_UNKNOWN
        file_name = f"{sample_group}_{normalized_page_type}_{capture_index_text}.jpg"
        manifest_rows.append(
            {
                "sample_group": sample_group,
                "page_type": normalized_page_type,
                "capture_index": capture_index_text,
                "file_name": file_name,
                "relative_path": f"screenshots/{file_name}",
                "brand_slug": brand_slug,
                "brand_name": brand_name,
                "platform": platform,
                "capture_method": capture_method,
                "source_batch": source_batch,
                "notes": "",
                "source_timestamp": (
                    record.source_timestamp.isoformat(timespec="milliseconds")
                    if record.source_timestamp is not None
                    else ""
                ),
                "screen_form": record.screen_form,
                "page_index_within_group": page_index_text,
                "raw_source_file": record.source_file,
                "page_role_phase": _phase_label(normalized_page_type, current_phase),
            }
        )

    metadata = {
        "group_count": current_group,
        "image_count": len(manifest_rows),
        "unknown_page_count": sum(row["page_type"] == PAGE_TYPE_UNKNOWN for row in manifest_rows),
        "comment_page_count": sum(row["page_type"] == PAGE_TYPE_COMMENT for row in manifest_rows),
        "anomalies": anomalies,
    }
    return manifest_rows, metadata


def write_session_outputs(
    *,
    session_root: Path,
    manifest_rows: Iterable[dict[str, str]],
    metadata: dict[str, object],
) -> SessionOutputPaths:
    session_root = Path(session_root)
    session_root.mkdir(parents=True, exist_ok=True)
    manifest_csv = session_root / "screenshot_manifest.csv"
    with manifest_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_COLUMNS)
        writer.writeheader()
        for row in manifest_rows:
            writer.writerow({column: row.get(column, "") for column in MANIFEST_COLUMNS})

    metadata_json = session_root / "metadata.json"
    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return SessionOutputPaths(manifest_csv=manifest_csv, metadata_json=metadata_json)
