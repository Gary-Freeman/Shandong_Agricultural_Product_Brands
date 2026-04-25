from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Iterable


PARSER_VERSION = "taobao_comment_ocr_v1"
PLATFORM = "taobao"
COMMENT_PAGE_TYPE = "comment"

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

COMMENT_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "comment_screenshot_file",
    "detail_screenshot_file",
    "screenshot_path",
    "ocr_path",
    "comment_id",
    "comment_index",
    "detail_title_text",
    "detail_shop_name",
    "raw_rating_text",
    "raw_comment_text",
    "raw_user_text",
    "raw_user_vip_text",
    "raw_user_level_text",
    "raw_purchase_quantity_text",
    "raw_comment_time_text",
    "raw_sku_text",
    "raw_repurchase_text",
    "raw_comment_tag_text",
    "raw_image_marker_text",
    "raw_followup_text",
    "raw_followup_time_text",
    "raw_like_count_text",
    "raw_seller_reply_text",
    "raw_extra_metadata_text",
    "comment_source_text",
    "has_88vip",
    "has_image",
    "has_followup",
    "has_seller_reply",
    "is_repurchase",
    "like_count_value",
    "parse_confidence",
    "is_truncated",
    "truncation_position",
    "layout_warning",
    "parser_version",
    "notes",
]

EXCLUSION_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "source_session_id",
    "sample_group",
    "comment_screenshot_file",
    "screenshot_path",
    "candidate_index",
    "excluded_text",
    "exclude_reason",
    "source_text",
    "parser_version",
    "notes",
]

RATING_MARKERS = ("超赞", "一般", "糟糕")
VIP_MARKERS = ("88VIP",)
FOLLOWUP_MARKERS = ("追评",)
SELLER_REPLY_MARKERS = ("商家回复", "卖家回复")
IMAGE_MARKERS = ("有图片", "共1张", "共2张", "共3张", "晒图")
NAVIGATION_MARKERS = ("全部评价", "有图", "最新", "好评", "差评", "筛选", "排序")
DEFAULT_REVIEW_MARKERS = ("此用户没有填写评价", "系统默认好评")
REPURCHASE_MARKERS = ("回购", "第2次", "第3次", "再次购买")
GENERIC_SHORT_REVIEW_MARKERS = ("好", "很好", "不错", "满意")
SHOP_OR_PRODUCT_NOISE_MARKERS = ("店铺", "商品详情", "客服", "推荐", "进店", "领券")
DATE_RE = re.compile(r"(20\d{2}[-./]\d{1,2}[-./]\d{1,2})")
LIKE_RE = re.compile(r"(?:点赞|赞)\s*(\d+)")
QUANTITY_RE = re.compile(r"(买了\d+[件盒斤袋包个])")
SKU_RE = re.compile(r"(规格[:：].+)")
LEVEL_RE = re.compile(r"[LV]\d+")
RELATIVE_TIME_RE = re.compile(r"(?:\d+\s*个?[日天月年时]|刚刚|昨天|今天)")
CHINESE_CHAR_RE = re.compile(r"[\u4e00-\u9fff]")
ASCII_ALPHA_RE = re.compile(r"[A-Za-z]")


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
    comment_csv: Path
    exclusion_csv: Path
    metadata_json: Path


@dataclass(frozen=True, slots=True)
class CommentExtractionResult:
    comment_rows: list[dict[str, str]]
    exclusion_rows: list[dict[str, str]]


@dataclass(frozen=True, slots=True)
class CommentCandidate:
    candidate_index: int
    blocks: list[OcrBlock]
    layout_warning: str = ""
    is_truncated: bool = False
    truncation_position: str = "none"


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
        clean = clean_text(text)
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


def read_comment_manifest_records(manifest_path: Path) -> list[ScreenshotManifestRecord]:
    manifest_path = Path(manifest_path)
    records: list[ScreenshotManifestRecord] = []
    with manifest_path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            if clean_text(row.get("page_type", "")).lower() != COMMENT_PAGE_TYPE:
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


def read_detail_lookup(detail_csv_path: Path) -> dict[tuple[str, str], dict[str, str]]:
    lookup: dict[tuple[str, str], dict[str, str]] = {}
    with Path(detail_csv_path).open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (clean_text(row["source_session_id"]), clean_text(row["sample_group"]))
            lookup[key] = {
                "detail_screenshot_file": clean_text(row.get("screenshot_file", "")),
                "detail_title_text": clean_text(row.get("raw_title", "")),
                "detail_shop_name": clean_text(row.get("raw_shop_name", "")),
            }
    return lookup


def _ordered_blocks(blocks: Iterable[OcrBlock]) -> list[OcrBlock]:
    return sorted(list(blocks), key=lambda item: (item.top, item.left, item.block_index))


def _join_unique_texts(texts: Iterable[str]) -> str:
    seen: set[str] = set()
    parts: list[str] = []
    for text in texts:
        clean = clean_text(text)
        if clean and clean not in seen:
            seen.add(clean)
            parts.append(clean)
    return " | ".join(parts)


def _is_navigation_text(text: str) -> bool:
    clean = clean_text(text)
    return clean in NAVIGATION_MARKERS


def _is_default_positive_text(text: str) -> bool:
    return any(marker in text for marker in DEFAULT_REVIEW_MARKERS)


def _is_generic_short_review(text: str) -> bool:
    return clean_text(text) in GENERIC_SHORT_REVIEW_MARKERS


def _is_shop_or_product_noise(text: str) -> bool:
    return any(marker in text for marker in SHOP_OR_PRODUCT_NOISE_MARKERS)


def _candidate_groups(blocks: list[OcrBlock]) -> list[CommentCandidate]:
    ordered = _ordered_blocks(blocks)
    if not ordered:
        return []
    screen_bottom = max(block.bottom for block in ordered)
    grouped: list[tuple[list[OcrBlock], str]] = []
    current: list[OcrBlock] = []
    pending_warning = ""
    last_bottom: int | None = None

    for block in ordered:
        if _is_navigation_text(block.text):
            grouped.append(([block], ""))
            current = []
            pending_warning = ""
            last_bottom = None
            continue

        if not current:
            current = [block]
            last_bottom = block.bottom
            continue

        vertical_gap = block.top - int(last_bottom or current[-1].bottom)
        if vertical_gap > 240:
            grouped.append((current, pending_warning))
            current = [block]
            pending_warning = "large_vertical_gap"
        elif vertical_gap > 120:
            grouped.append((current, pending_warning))
            current = [block]
            pending_warning = "possible_stitch_gap"
        else:
            current.append(block)
        last_bottom = block.bottom

    if current:
        grouped.append((current, pending_warning))

    candidates: list[CommentCandidate] = []
    for index, (group, warning) in enumerate(grouped, start=1):
        top = min(block.top for block in group)
        bottom = max(block.bottom for block in group)
        truncated = False
        position = "none"
        final_warning = warning
        if top <= 60:
            truncated = True
            position = "top"
            final_warning = final_warning or "top_cutoff"
        if screen_bottom >= 1500 and bottom >= screen_bottom - 200:
            truncated = True
            position = "bottom"
            final_warning = final_warning or "bottom_cutoff"
        candidates.append(
            CommentCandidate(
                candidate_index=index,
                blocks=group,
                layout_warning=final_warning,
                is_truncated=truncated,
                truncation_position=position,
            )
        )
    return candidates


def _detail_fields(
    detail_lookup: dict[tuple[str, str], dict[str, str]],
    source_session_id: str,
    sample_group: str,
) -> dict[str, str]:
    return detail_lookup.get(
        (source_session_id, sample_group),
        {
            "detail_screenshot_file": f"{sample_group}_detail_01.jpg",
            "detail_title_text": "",
            "detail_shop_name": "",
        },
    )


def _build_exclusion_row(
    record: ScreenshotManifestRecord,
    source_session_id: str,
    candidate_index: int,
    source_text: str,
    exclude_reason: str,
    notes: str = "",
) -> dict[str, str]:
    return {
        "brand_slug": record.brand_slug,
        "brand_name": record.brand_name,
        "platform": record.platform,
        "source_session_id": source_session_id,
        "sample_group": record.sample_group,
        "comment_screenshot_file": record.file_name,
        "screenshot_path": record.relative_path,
        "candidate_index": str(candidate_index),
        "excluded_text": source_text,
        "exclude_reason": exclude_reason,
        "source_text": source_text,
        "parser_version": PARSER_VERSION,
        "notes": notes,
    }


def _extract_date_and_sku(texts: list[str]) -> tuple[str, str]:
    for text in texts:
        date_match = DATE_RE.search(text)
        sku_match = SKU_RE.search(text)
        if date_match or sku_match:
            return (
                clean_text(date_match.group(1)) if date_match else "",
                clean_text(sku_match.group(1)) if sku_match else "",
            )
    return "", ""


def _extract_user_text(texts: list[str]) -> str:
    for text in texts:
        if "***" in text or "用户" in text or "买家" in text or text.startswith("户_") or text.endswith("户"):
            return text
    return ""


def _extract_level_text(texts: list[str]) -> str:
    for text in texts:
        if LEVEL_RE.fullmatch(text):
            return text
    return ""


def _cn_char_count(text: str) -> int:
    return len(CHINESE_CHAR_RE.findall(text))


def _ascii_alpha_count(text: str) -> int:
    return len(ASCII_ALPHA_RE.findall(text))


def _looks_like_meaningful_comment_text(text: str) -> bool:
    clean = clean_text(text)
    if len(clean) < 6:
        return False
    if _cn_char_count(clean) < 4:
        return False
    if _ascii_alpha_count(clean) > max(2, len(clean) // 3):
        return False
    return True


def _has_comment_metadata_signal(
    *,
    user_text: str,
    comment_time_text: str,
    image_text: str,
    followup_text: str,
    seller_reply_text: str,
    like_text: str,
    repurchase_text: str,
) -> bool:
    return any([user_text, comment_time_text, image_text, followup_text, seller_reply_text, like_text, repurchase_text])


def _extract_comment_text(texts: list[str], ignored: set[str]) -> str:
    candidates: list[tuple[int, str]] = []
    for text in texts:
        if text in ignored:
            continue
        if DATE_RE.search(text) or text.startswith("商家回复") or text.startswith("追评"):
            continue
        if QUANTITY_RE.search(text) or LIKE_RE.search(text):
            continue
        if _is_navigation_text(text) or _is_default_positive_text(text) or _is_shop_or_product_noise(text):
            continue
        score = (_cn_char_count(text) * 4) + len(text) - (_ascii_alpha_count(text) * 2)
        candidates.append((score, text))
    if not candidates:
        return ""
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def _parse_comment_candidate(
    record: ScreenshotManifestRecord,
    source_session_id: str,
    candidate: CommentCandidate,
    detail_fields: dict[str, str],
    ocr_path: str,
) -> tuple[dict[str, str] | None, dict[str, str] | None]:
    texts = [block.text for block in _ordered_blocks(candidate.blocks)]
    source_text = _join_unique_texts(texts)
    if not texts:
        return None, None

    if all(_is_navigation_text(text) for text in texts):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "navigation_or_filter_text",
        )
    if any(_is_default_positive_text(text) for text in texts):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "default_positive_review",
        )
    if all(_is_shop_or_product_noise(text) for text in texts):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "shop_or_product_noise",
        )

    rating_text = next((text for text in texts if text in RATING_MARKERS), "")
    user_text = _extract_user_text(texts)
    vip_text = next((text for text in texts if any(marker in text for marker in VIP_MARKERS)), "")
    level_text = _extract_level_text(texts)
    comment_time_text, sku_text = _extract_date_and_sku(texts)
    if not comment_time_text:
        relative_time_text = next((text for text in texts if RELATIVE_TIME_RE.search(text)), "")
        if relative_time_text:
            comment_time_text = clean_text(relative_time_text)
    quantity_text = next((text for text in texts if QUANTITY_RE.search(text)), "")
    repurchase_text = next((text for text in texts if any(marker in text for marker in REPURCHASE_MARKERS)), "")
    image_text = next((text for text in texts if any(marker in text for marker in IMAGE_MARKERS)), "")
    followup_text = next((text for text in texts if any(text.startswith(marker) for marker in FOLLOWUP_MARKERS)), "")
    followup_time_match = DATE_RE.search(followup_text)
    seller_reply_text = next((text for text in texts if any(marker in text for marker in SELLER_REPLY_MARKERS)), "")
    like_text = next((text for text in texts if LIKE_RE.search(text)), "")
    like_match = LIKE_RE.search(like_text)
    ignored = {rating_text, user_text, vip_text, level_text, quantity_text, repurchase_text, image_text, followup_text, seller_reply_text, like_text}
    comment_text = _extract_comment_text(texts, ignored)

    if not comment_text:
        exclude_reason = "truncated_without_body" if candidate.is_truncated else "no_comment_body"
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            exclude_reason,
        )
    if _is_generic_short_review(comment_text) and not (comment_time_text or sku_text or seller_reply_text or followup_text):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "too_short_generic",
        )
    if not _looks_like_meaningful_comment_text(comment_text):
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "too_short_generic",
        )
    if not _has_comment_metadata_signal(
        user_text=user_text,
        comment_time_text=comment_time_text,
        image_text=image_text,
        followup_text=followup_text,
        seller_reply_text=seller_reply_text,
        like_text=like_text,
        repurchase_text=repurchase_text,
    ) and _cn_char_count(comment_text) < 8:
        return None, _build_exclusion_row(
            record,
            source_session_id,
            candidate.candidate_index,
            source_text,
            "no_comment_body",
        )

    notes: list[str] = []
    confidence = "high"
    if not (user_text or comment_time_text or sku_text):
        confidence = "medium"
        notes.append("missing_comment_metadata")
    if candidate.is_truncated:
        confidence = "low"
        notes.append(f"{candidate.truncation_position}_truncated")

    row = {
        "brand_slug": record.brand_slug,
        "brand_name": record.brand_name,
        "platform": record.platform,
        "source_session_id": source_session_id,
        "sample_group": record.sample_group,
        "comment_screenshot_file": record.file_name,
        "detail_screenshot_file": detail_fields["detail_screenshot_file"],
        "screenshot_path": record.relative_path,
        "ocr_path": ocr_path,
        "comment_id": "",
        "comment_index": "",
        "detail_title_text": detail_fields["detail_title_text"],
        "detail_shop_name": detail_fields["detail_shop_name"],
        "raw_rating_text": rating_text,
        "raw_comment_text": comment_text,
        "raw_user_text": user_text,
        "raw_user_vip_text": vip_text,
        "raw_user_level_text": level_text,
        "raw_purchase_quantity_text": quantity_text,
        "raw_comment_time_text": comment_time_text,
        "raw_sku_text": sku_text,
        "raw_repurchase_text": repurchase_text,
        "raw_comment_tag_text": "",
        "raw_image_marker_text": image_text,
        "raw_followup_text": followup_text,
        "raw_followup_time_text": clean_text(followup_time_match.group(1)) if followup_time_match else "",
        "raw_like_count_text": like_text,
        "raw_seller_reply_text": seller_reply_text,
        "raw_extra_metadata_text": "",
        "comment_source_text": source_text,
        "has_88vip": "1" if vip_text else "0",
        "has_image": "1" if image_text else "0",
        "has_followup": "1" if followup_text else "0",
        "has_seller_reply": "1" if seller_reply_text else "0",
        "is_repurchase": "1" if repurchase_text else "0",
        "like_count_value": like_match.group(1) if like_match else "",
        "parse_confidence": confidence,
        "is_truncated": "1" if candidate.is_truncated else "0",
        "truncation_position": candidate.truncation_position,
        "layout_warning": candidate.layout_warning,
        "parser_version": PARSER_VERSION,
        "notes": ";".join(notes),
    }
    return row, None


def extract_comment_rows(
    record: ScreenshotManifestRecord,
    blocks: list[OcrBlock],
    *,
    detail_lookup: dict[tuple[str, str], dict[str, str]],
    ocr_path: str,
) -> CommentExtractionResult:
    source_session_id = record.source_batch
    detail_fields = _detail_fields(detail_lookup, source_session_id, record.sample_group)
    comment_rows: list[dict[str, str]] = []
    exclusion_rows: list[dict[str, str]] = []
    for candidate in _candidate_groups(blocks):
        row, exclusion = _parse_comment_candidate(record, source_session_id, candidate, detail_fields, ocr_path)
        if row is not None:
            comment_rows.append(row)
        if exclusion is not None:
            exclusion_rows.append(exclusion)
    for index, row in enumerate(comment_rows, start=1):
        row["comment_index"] = str(index)
        row["comment_id"] = f"{record.brand_slug}_{record.platform}_comment_{record.sample_group}_{index:04d}"
    return CommentExtractionResult(comment_rows=comment_rows, exclusion_rows=exclusion_rows)


def reindex_comment_rows(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    ordered_rows = sorted(
        [dict(row) for row in rows],
        key=lambda row: (
            clean_text(row.get("sample_group", "")),
            clean_text(row.get("comment_screenshot_file", "")),
            int(clean_text(row.get("comment_index", "0")) or "0"),
        ),
    )
    counters: dict[tuple[str, str, str], int] = {}
    for row in ordered_rows:
        key = (
            clean_text(row.get("brand_slug", "")),
            clean_text(row.get("platform", "")),
            clean_text(row.get("sample_group", "")),
        )
        counters[key] = counters.get(key, 0) + 1
        index = counters[key]
        row["comment_index"] = str(index)
        row["comment_id"] = f"{key[0]}_{key[1]}_comment_{key[2]}_{index:04d}"
    return ordered_rows


def _write_csv(path: Path, fieldnames: list[str], rows: Iterable[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({name: row.get(name, "") for name in fieldnames})


def _write_ocr_text_files(output_dir: Path, ocr_blocks: list[OcrBlock]) -> None:
    grouped: dict[str, list[OcrBlock]] = {}
    for block in _ordered_blocks(ocr_blocks):
        grouped.setdefault(block.sample_group, []).append(block)
    for sample_group, sample_blocks in grouped.items():
        text = "\n".join(block.text for block in _ordered_blocks(sample_blocks))
        path = output_dir / "screens" / sample_group / "ocr.txt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def write_ocr_outputs(
    *,
    output_dir: Path,
    ocr_blocks: list[OcrBlock],
    comment_rows: list[dict[str, str]],
    exclusion_rows: list[dict[str, str]],
    metadata: dict[str, object],
) -> OcrOutputPaths:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    blocks_csv = output_dir / "ocr_text_by_screenshot.csv"
    comment_csv = output_dir / "taobao_comment_raw_ocr.csv"
    exclusion_csv = output_dir / "taobao_comment_exclusion_sample.csv"
    metadata_json = output_dir / "metadata.json"

    _write_csv(
        blocks_csv,
        OCR_BLOCK_COLUMNS,
        [
            {
                **asdict(block),
                "bounds": block.bounds,
                "center_x": block.center_x,
                "center_y": block.center_y,
            }
            for block in _ordered_blocks(ocr_blocks)
        ],
    )
    _write_csv(comment_csv, COMMENT_COLUMNS, comment_rows)
    _write_csv(exclusion_csv, EXCLUSION_COLUMNS, exclusion_rows)
    _write_ocr_text_files(output_dir, ocr_blocks)
    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return OcrOutputPaths(
        blocks_csv=blocks_csv,
        comment_csv=comment_csv,
        exclusion_csv=exclusion_csv,
        metadata_json=metadata_json,
    )
