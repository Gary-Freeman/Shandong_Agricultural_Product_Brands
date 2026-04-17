from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Iterable

from scripts.pinduoduo._listing_session import OUTPUT_COLUMNS


PARSER_VERSION = "pdd_listing_ocr_v1"
NOTES = "ocr_recovered_from_screen"
SCREEN_WIDTH = 1080
CONTENT_TOP = 320
TITLE_LOOKBACK_PX = 280
TITLE_ROW_GAP_PX = 85
MAX_TITLE_ROWS = 2
TITLE_ROW_TOP_TOLERANCE_PX = 12

OCR_BLOCK_COLUMNS = [
    "session_id",
    "screen_index",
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

_PRICE_RE = re.compile(r"[\uffe5\u00a5]\s*(\d+(?:\.\d+)?)")
_COUPON_PRICE_RE = re.compile(r"\u5238\u540e(?:\u4ef7)?\s*[\uffe5\u00a5]?\s*(\d+(?:\.\d+)?)")
_TIME_RE = re.compile(r"^\d{1,2}:\d{2}$")
_NOISE_TEXTS = {
    "\u7efc\u5408",
    "\u7efc\u5408?",
    "\u9500\u91cf",
    "\u4ef7\u683c",
    "\u54c1\u724c",
    "\u7b5b\u9009",
    "\u7b5b\u9009\u4e09",
}
_NOISE_CONTAINS = (
    "\u5546\u54c1\u00b7",
    "\u62fc\u591a\u591a",
    "\u641c\u7d22",
)
_SERVICE_MARKERS = (
    "\u574f\u4e86\u5305\u8d54",
    "\u5148\u7528\u540e\u4ed8",
    "\u9650\u8d2d",
    "\u96501\u4ef6",
    "\u7acb\u51cf",
    "\u5305\u90ae",
    "\u5305\u9000",
    "\u9000\u8d27\u5305\u8fd0\u8d39",
)
_HEAT_MARKERS = (
    "\u4eba\u62fc\u5355",
    "\u4eba\u4e0b\u5355",
    "\u5df2\u62fc",
    "\u5df2\u62a2",
    "\u672c\u5e97\u5df2\u62fc",
    "\u5168\u5e97\u603b\u552e",
)


@dataclass(frozen=True, slots=True)
class OcrBlock:
    screen_index: int
    block_index: int
    text: str
    confidence: float
    left: int
    top: int
    right: int
    bottom: int
    screenshot_path: str = ""

    @property
    def bounds(self) -> str:
        return _bounds_to_string(self.left, self.top, self.right, self.bottom)

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

    @property
    def center_y(self) -> float:
        return (self.top + self.bottom) / 2


@dataclass(frozen=True, slots=True)
class RecoveryOutputPaths:
    blocks_csv: Path
    raw_csv: Path
    metadata_json: Path


def ocr_result_to_blocks(
    *,
    screen_index: int,
    ocr_result: Iterable[object] | None,
    min_confidence: float = 0.0,
    screenshot_path: str = "",
) -> list[OcrBlock]:
    blocks: list[OcrBlock] = []
    for item in ocr_result or []:
        try:
            points, text, confidence = item  # type: ignore[misc]
            xs = [float(point[0]) for point in points]
            ys = [float(point[1]) for point in points]
            confidence_value = float(confidence)
        except (TypeError, ValueError, IndexError):
            continue
        if confidence_value < min_confidence:
            continue
        clean_text = _clean_text(str(text))
        if not clean_text:
            continue
        blocks.append(
            OcrBlock(
                screen_index=screen_index,
                block_index=len(blocks) + 1,
                text=clean_text,
                confidence=confidence_value,
                left=round(min(xs)),
                top=round(min(ys)),
                right=round(max(xs)),
                bottom=round(max(ys)),
                screenshot_path=screenshot_path,
            )
        )
    return blocks


def _clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def _bounds_to_string(left: int, top: int, right: int, bottom: int) -> str:
    return f"[{left},{top}][{right},{bottom}]"


def _block_column(block: OcrBlock) -> int:
    return 0 if block.center_x < SCREEN_WIDTH / 2 else 1


def _same_column(left: OcrBlock, right: OcrBlock) -> bool:
    return _block_column(left) == _block_column(right)


def _is_price_text(text: str) -> bool:
    return bool(_PRICE_RE.search(text) or _COUPON_PRICE_RE.search(text))


def _extract_price_text(text: str) -> str:
    coupon_match = _COUPON_PRICE_RE.search(text)
    price_match = _PRICE_RE.search(text)
    if coupon_match:
        amount = coupon_match.group(1)
        return f"\u5238\u540e \uffe5 {amount}"
    if price_match:
        amount = price_match.group(1)
        return f"\uffe5 {amount}"
    return ""


def _is_noise_text(block: OcrBlock) -> bool:
    text = _clean_text(block.text)
    if not text:
        return True
    if block.top < CONTENT_TOP:
        return True
    if text in _NOISE_TEXTS or _TIME_RE.fullmatch(text):
        return True
    return any(marker in text for marker in _NOISE_CONTAINS)


def _is_service_or_heat_text(text: str) -> bool:
    return any(marker in text for marker in (*_SERVICE_MARKERS, *_HEAT_MARKERS))


def _is_title_candidate(block: OcrBlock) -> bool:
    text = _clean_text(block.text)
    if _is_noise_text(block) or _is_price_text(text) or _is_service_or_heat_text(text):
        return False
    if len(text) < 4:
        return False
    return True


def _title_blocks_for_price(price_block: OcrBlock, blocks: list[OcrBlock]) -> list[OcrBlock]:
    candidates = [
        block
        for block in blocks
        if _same_column(block, price_block)
        and block.bottom <= price_block.top
        and price_block.top - block.top <= TITLE_LOOKBACK_PX
        and _is_title_candidate(block)
    ]
    candidates.sort(key=lambda item: (item.top, item.left))
    if not candidates:
        return []

    title_blocks = [candidates[-1]]
    title_rows = [candidates[-1].top]
    cursor = candidates[-1]
    for candidate in reversed(candidates[:-1]):
        belongs_to_existing_row = any(
            abs(candidate.top - row_top) <= TITLE_ROW_TOP_TOLERANCE_PX for row_top in title_rows
        )
        if len(title_rows) >= MAX_TITLE_ROWS and not belongs_to_existing_row:
            break
        if cursor.top - candidate.top > TITLE_ROW_GAP_PX:
            break
        title_blocks.append(candidate)
        if not belongs_to_existing_row:
            title_rows.append(candidate.top)
        cursor = candidate

    title_blocks.sort(key=lambda item: (item.top, item.left))
    return title_blocks


def _related_blocks(title_blocks: list[OcrBlock], price_block: OcrBlock, blocks: list[OcrBlock]) -> list[OcrBlock]:
    if not title_blocks:
        return [price_block]
    top = min(block.top for block in title_blocks)
    bottom = price_block.bottom + 45
    return [
        block
        for block in blocks
        if _same_column(block, price_block) and top <= block.top <= bottom and not _is_noise_text(block)
    ]


def _join_block_text(blocks: Iterable[OcrBlock]) -> str:
    return " ".join(_clean_text(block.text) for block in blocks if _clean_text(block.text)).strip()


def _classify_related_text(blocks: Iterable[OcrBlock]) -> tuple[str, str]:
    heat_parts: list[str] = []
    service_parts: list[str] = []
    for block in sorted(blocks, key=lambda item: (item.top, item.left)):
        text = _clean_text(block.text)
        if any(marker in text for marker in _HEAT_MARKERS) and text not in heat_parts:
            heat_parts.append(text)
        for marker in _SERVICE_MARKERS:
            if marker in text and marker not in service_parts:
                service_parts.append(marker)
    return " | ".join(heat_parts), " | ".join(service_parts)


def _bounds_for_blocks(blocks: list[OcrBlock]) -> str:
    return _bounds_to_string(
        min(block.left for block in blocks),
        min(block.top for block in blocks),
        max(block.right for block in blocks),
        max(block.bottom for block in blocks),
    )


def extract_listing_cards_from_ocr_blocks(
    blocks: Iterable[OcrBlock],
    *,
    brand_slug: str,
    search_keyword: str,
    session_id: str,
    screen_index: int,
    screenshot_path: str,
    ocr_path: str,
    capture_time: str,
) -> list[dict[str, object]]:
    ordered_blocks = sorted(list(blocks), key=lambda item: (item.top, item.left))
    price_blocks = [block for block in ordered_blocks if _is_price_text(block.text)]

    cards: list[dict[str, object]] = []
    seen: set[tuple[int, str, str]] = set()
    for price_block in price_blocks:
        title_blocks = _title_blocks_for_price(price_block, ordered_blocks)
        if not title_blocks:
            continue

        title = _join_block_text(title_blocks)
        price_text = _extract_price_text(price_block.text)
        key = (_block_column(price_block), title, price_text)
        if key in seen:
            continue
        seen.add(key)

        related = _related_blocks(title_blocks, price_block, ordered_blocks)
        heat_text, service_text = _classify_related_text(related)
        source_text = " | ".join(
            _clean_text(block.text)
            for block in sorted(related, key=lambda item: (item.top, item.left))
            if _clean_text(block.text)
        )
        cards.append(
            {
                "brand_slug": brand_slug,
                "platform": "pinduoduo",
                "search_keyword": search_keyword,
                "session_id": session_id,
                "screen_index": screen_index,
                "card_index": len(cards) + 1,
                "raw_title": title,
                "raw_price_text": price_text,
                "raw_heat_text": heat_text,
                "raw_service_text": service_text,
                "source_text": source_text,
                "title_bounds": _bounds_for_blocks(title_blocks),
                "card_bounds": _bounds_for_blocks(related),
                "screenshot_path": screenshot_path,
                "xml_path": "",
                "ocr_path": ocr_path,
                "capture_time": capture_time,
                "parser_version": PARSER_VERSION,
                "notes": NOTES,
            }
        )
    return cards


def ocr_block_to_record(block: OcrBlock, *, session_id: str, screenshot_path: str) -> dict[str, object]:
    return {
        **asdict(block),
        "session_id": session_id,
        "bounds": block.bounds,
        "center_x": block.center_x,
        "center_y": block.center_y,
        "screenshot_path": block.screenshot_path or screenshot_path,
    }


def write_recovery_outputs(
    *,
    output_dir: Path,
    ocr_blocks: Iterable[OcrBlock],
    cards: Iterable[dict[str, object]],
    metadata: dict[str, object],
) -> RecoveryOutputPaths:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    blocks_csv = output_dir / "ocr_text_by_screen.csv"
    raw_csv = output_dir / "pinduoduo_listings_raw_ocr.csv"
    metadata_json = output_dir / "metadata.json"

    session_id = str(metadata.get("source_session_id", ""))
    with blocks_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OCR_BLOCK_COLUMNS)
        writer.writeheader()
        for block in ocr_blocks:
            record = ocr_block_to_record(block, session_id=session_id, screenshot_path="")
            writer.writerow({column: record.get(column, "") for column in OCR_BLOCK_COLUMNS})

    with raw_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        for card in cards:
            writer.writerow({column: card.get(column, "") for column in OUTPUT_COLUMNS})

    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return RecoveryOutputPaths(blocks_csv=blocks_csv, raw_csv=raw_csv, metadata_json=metadata_json)
