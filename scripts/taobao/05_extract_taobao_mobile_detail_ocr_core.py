from __future__ import annotations

import csv
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import re
from typing import Iterable, Mapping


PARSER_VERSION = "taobao_detail_top_ocr_v1"
PLATFORM = "taobao"
DETAIL_PAGE_TYPE = "detail"
TOP_HEIGHT = 2400
SHOP_PROBE_BOTTOM = 5200
BAND_LAYOUT = (
    ("title_price", 0, 980),
    ("service", 980, 1260),
    ("sku", 1260, 1760),
    ("shop", 1760, TOP_HEIGHT),
)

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
    "source_detail_image",
    "band_id",
    "band_name",
    "band_top",
    "band_bottom",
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
    source_detail_image: str = ""
    band_id: int = 0
    band_name: str = ""
    band_top: int = 0
    band_bottom: int = 0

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


@dataclass(frozen=True, slots=True)
class DetailBand:
    band_name: str
    band_index: int
    band_top: int
    band_bottom: int


@dataclass(frozen=True, slots=True)
class DetailBandArtifact:
    band: DetailBand
    crop_path: Path
    ocr_path: Path
    ocr_text: str = ""


def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", str(value)).strip()


def _nominal_band_for_block(top: int, bottom: int) -> DetailBand | None:
    center_y = (top + bottom) / 2
    for index, (name, band_top, band_bottom) in enumerate(BAND_LAYOUT, start=1):
        in_band = band_top <= center_y < band_bottom
        if index == len(BAND_LAYOUT):
            in_band = band_top <= center_y <= band_bottom
        if in_band:
            return DetailBand(
                band_name=name,
                band_index=index,
                band_top=band_top,
                band_bottom=band_bottom,
            )
    return None


def ocr_result_to_blocks(
    *,
    source_session_id: str,
    sample_group: str,
    page_type: str,
    capture_index: str,
    screenshot_path: str,
    ocr_result: Iterable[object] | None,
    min_confidence: float = 0.0,
    y_offset: int = 0,
    source_detail_image: str | None = None,
    band: DetailBand | None = None,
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
        left = round(min(xs))
        top = round(min(ys)) + int(y_offset)
        right = round(max(xs))
        bottom = round(max(ys)) + int(y_offset)
        resolved_band = band if band is not None else _nominal_band_for_block(top, bottom)
        blocks.append(
            OcrBlock(
                source_session_id=source_session_id,
                sample_group=sample_group,
                page_type=page_type,
                capture_index=capture_index,
                block_index=len(blocks) + 1,
                text=clean,
                confidence=confidence_value,
                left=left,
                top=top,
                right=right,
                bottom=bottom,
                screenshot_path=screenshot_path,
                source_detail_image=source_detail_image or screenshot_path,
                band_id=resolved_band.band_index if resolved_band is not None else 0,
                band_name=resolved_band.band_name if resolved_band is not None else "",
                band_top=resolved_band.band_top if resolved_band is not None else 0,
                band_bottom=resolved_band.band_bottom if resolved_band is not None else 0,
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


PRICE_RE = re.compile(r"(?:券后|券后价|到手价)?\s*[￥¥]\s*\d+(?:\.\d+)?")
SALES_RE = re.compile(r"(?:已售|已卖|销量)\s*[\d.]+万?\+?")
SHOP_PLATFORM_BADGES = ("淘宝", "天猫")
STOP_MARKERS = ("评价", "问大家", "店铺推荐", "宝贝详情", "产品参数")
SUBSIDY_MARKERS = ("补贴", "优惠", "券", "立减", "百亿")
SERVICE_MARKERS = ("7天无理由", "假一赔", "退货", "极速退款", "坏单包退", "不支持7天无理由")
DELIVERY_MARKERS = ("山东", "济南", "快递", "免运费", "发货", "产地")
DELIVERY_ACTION_MARKERS = ("快递", "免运费", "发货", "产地")
SHOP_MARKERS = ("旗舰店", "专营店", "店", "进店")
SHOP_SCORE_MARKERS = ("宝贝质量", "物流速度", "服务保障", "服务态度", "店铺评分")
SHOP_FANS_RE = re.compile(r"\d+(?:\.\d+)?万?粉丝")
SKU_COUNT_RE = re.compile(r"共\s*\d+\s*款")
SKU_OPTION_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:斤|kg|KG|克|g|G)")
PRICE_FRAGMENT_RE = re.compile(r"^(?:券后￥|券后¥|到手价￥|到手价¥|￥|¥|\d+|\.\d+)$")
SHOP_NAME_RE = re.compile(r".+(?:旗舰店|专营店|企业店|小店|商行|店)$")
SHOP_NAME_PREFIX_RE = re.compile(r"^(.+?(?:旗舰店|专营店|企业店|小店|商行))")
PURE_DIGITS_RE = re.compile(r"^\d+(?:\.\d+)?$")
TITLE_NEGATIVE_MARKERS = (
    "评价",
    "视频",
    "图集",
    "宝贝讲解",
    "回头客",
    "平台礼金",
    "官方立减",
    "新客",
    "结束",
    "套装",
    "直播",
    "可再享",
    "评价：",
    "评价:",
    "讲解",
)
TITLE_POSITIVE_MARKERS = ("章丘", "大葱", "铁杆", "甜葱", "蔬菜", "葱头", "新鲜", "正宗", "特产")
SHOP_METRIC_MARKERS = ("回头客", "评分", "同行", "老店", "粉丝", "进店", "体验分")
TITLE_NOISE_RE = re.compile(r"(?:凑单|可再享|满\d+减\d+|满\d+件|淘金币|已报|直降)")
SHOP_REGION_MARKERS = ("进店", "全部宝贝", "宝贝质量", "物流速度", "服务保障", "粉丝", "关注")
SHOP_CARD_ACTION_MARKERS = ("+关注", "进店逛逛", "进店领福利", "进店领红包", "全部宝贝")
SHOP_CARD_HEADER_NOISE_MARKERS = ("良心好货真便宜", "农场直发", "先用后付", "最高可领", "下单满", "店铺推荐", "拼单好物", "热销好评")
SHORT_SCREEN_TITLE_MIN_TOP = 1500
SHORT_SCREEN_TITLE_MAX_TOP = 2250
SHORT_SCREEN_DELIVERY_MIN_TOP = 2200
SHORT_SCREEN_DELIVERY_MAX_TOP = 2800
TITLE_SUFFIX_MARKER = "送礼"
TITLE_PREFIX_NOISE = ("淘宝吃货", "产地优选", "淘工厂", "天猫")
TITLE_EXCLUDED_BLOCK_TEXTS = (
    "先用后付",
    "先>",
    "先入",
    "先",
    "领取>",
    "凑单>",
    "可再享：",
    "满200减25",
    "满2件9.5折",
)
TITLE_FOCUS_TOP = 1700
TITLE_FOCUS_BOTTOM = 2350


def _ordered_blocks(blocks: Iterable[OcrBlock]) -> list[OcrBlock]:
    return sorted(list(blocks), key=lambda item: (item.top, item.left, item.block_index))


def build_detail_bands(
    *,
    image_width: int,
    image_height: int,
    top_height: int = TOP_HEIGHT,
) -> list[DetailBand]:
    _ = image_width
    clipped_bottom = min(image_height, top_height)
    return [
        DetailBand(
            band_name=name,
            band_index=index,
            band_top=min(top, clipped_bottom),
            band_bottom=min(bottom, clipped_bottom),
        )
        for index, (name, top, bottom) in enumerate(BAND_LAYOUT, start=1)
    ]


def build_title_focus_band(*, image_height: int) -> DetailBand | None:
    top = min(TITLE_FOCUS_TOP, image_height)
    bottom = min(TITLE_FOCUS_BOTTOM, image_height)
    if bottom <= top:
        return None
    return DetailBand(
        band_name="title_focus",
        band_index=len(BAND_LAYOUT) + 1,
        band_top=top,
        band_bottom=bottom,
    )


def adjust_band_edge(
    *,
    nominal_edge: int,
    min_edge: int,
    max_edge: int,
    row_density_lookup: Mapping[int, int],
) -> int:
    candidates = [
        (row, density)
        for row, density in row_density_lookup.items()
        if min_edge <= int(row) <= max_edge
    ]
    if not candidates:
        return nominal_edge
    best_row, _ = min(candidates, key=lambda item: (item[1], abs(item[0] - nominal_edge), item[0]))
    return int(best_row)


def refine_detail_bands(
    initial_bands: Iterable[DetailBand],
    row_density_lookup: Mapping[int, int],
    tolerance: int = 80,
) -> list[DetailBand]:
    bands = list(initial_bands)
    if not bands:
        return []

    refined_edges: list[int] = [bands[0].band_top]
    for index, band in enumerate(bands[:-1]):
        min_edge = max(band.band_top, band.band_bottom - tolerance)
        max_edge = min(bands[index + 1].band_bottom, band.band_bottom + tolerance)
        refined_edges.append(
            adjust_band_edge(
                nominal_edge=band.band_bottom,
                min_edge=min_edge,
                max_edge=max_edge,
                row_density_lookup=row_density_lookup,
            )
        )
    refined_edges.append(bands[-1].band_bottom)

    # Keep shared edges monotonic so adjacent bands stay continuous.
    monotonic_edges: list[int] = [refined_edges[0]]
    for edge in refined_edges[1:]:
        monotonic_edges.append(max(monotonic_edges[-1], edge))

    return [
        DetailBand(
            band_name=band.band_name,
            band_index=band.band_index,
            band_top=monotonic_edges[index],
            band_bottom=monotonic_edges[index + 1],
        )
        for index, band in enumerate(bands)
    ]


def band_file_stem(file_name: str, band_name: str) -> str:
    return f"{Path(file_name).stem}_{band_name}"


def build_band_ocr_path(*, sample_group: str, file_name: str, band_name: str) -> str:
    return f"screens/{sample_group}/{band_file_stem(file_name, band_name)}.ocr.txt"


def build_band_crop_path(*, sample_group: str, file_name: str, band_name: str) -> str:
    return f"bands/{sample_group}/{band_file_stem(file_name, band_name)}.jpg"


def nominal_row_density_lookup(image_height: int, nominal_edges: Iterable[int]) -> dict[int, int]:
    lookup = {row: 1 for row in range(max(0, int(image_height)))}
    for edge in nominal_edges:
        edge_value = int(edge)
        if 0 <= edge_value < image_height:
            lookup[edge_value] = 0
    return lookup


def _top_blocks(blocks: Iterable[OcrBlock]) -> list[OcrBlock]:
    ordered = _ordered_blocks(blocks)
    stop_top: int | None = None
    for block in ordered:
        if block.top < 700:
            continue
        if any(marker in block.text for marker in STOP_MARKERS):
            stop_top = block.top
            break
    if stop_top is None:
        stop_top = 1900
    return [block for block in ordered if block.top < stop_top and block.top <= 1900]


def _band_for_block(block: OcrBlock) -> DetailBand | None:
    if block.band_name and block.band_id > 0:
        return DetailBand(
            band_name=block.band_name,
            band_index=block.band_id,
            band_top=block.band_top,
            band_bottom=block.band_bottom,
        )
    return _nominal_band_for_block(block.top, block.bottom)


def blocks_for_band(
    blocks: Iterable[OcrBlock],
    band_name: str,
    *,
    source_detail_image: str | None = None,
) -> list[OcrBlock]:
    matched: list[OcrBlock] = []
    for block in blocks:
        if source_detail_image is not None:
            block_source = block.source_detail_image or block.screenshot_path
            if block_source != source_detail_image:
                continue
        band = _band_for_block(block)
        if band is not None and band.band_name == band_name:
            matched.append(block)
    return _ordered_blocks(matched)


def _join_unique_texts(texts: Iterable[str]) -> str:
    seen: set[str] = set()
    parts: list[str] = []
    for text in texts:
        clean = clean_text(text)
        if clean and clean not in seen:
            parts.append(clean)
            seen.add(clean)
    return " | ".join(parts)


def _first_nonempty(*values: str) -> str:
    for value in values:
        clean = clean_text(value)
        if clean:
            return clean
    return ""


def _first_matching_text(blocks: Iterable[OcrBlock], pattern: re.Pattern[str]) -> str:
    for block in _ordered_blocks(blocks):
        match = pattern.search(block.text)
        if match:
            return clean_text(match.group(0))
    return ""


def _texts_containing(blocks: Iterable[OcrBlock], markers: tuple[str, ...]) -> list[str]:
    return [block.text for block in _ordered_blocks(blocks) if any(marker in block.text for marker in markers)]


def _first_text_containing(blocks: Iterable[OcrBlock], markers: tuple[str, ...]) -> str:
    for block in _ordered_blocks(blocks):
        if any(marker in block.text for marker in markers):
            return block.text
    return ""


def _shop_platform_badge(blocks: Iterable[OcrBlock]) -> str:
    for block in _ordered_blocks(blocks):
        text = clean_text(block.text)
        if text in SHOP_PLATFORM_BADGES:
            return text
    return ""


def _sku_option_texts(blocks: Iterable[OcrBlock]) -> list[str]:
    return [
        block.text
        for block in _ordered_blocks(blocks)
        if SKU_OPTION_RE.search(block.text) and not SKU_COUNT_RE.search(block.text)
    ]


def _sku_count_text(blocks: Iterable[OcrBlock]) -> str:
    for block in _ordered_blocks(blocks):
        match = SKU_COUNT_RE.search(block.text)
        if match:
            return clean_text(match.group(0))
    return ""


def _delivery_texts(blocks: Iterable[OcrBlock]) -> list[str]:
    texts: list[str] = []
    for block in _ordered_blocks(blocks):
        text = block.text
        if any(marker in text for marker in DELIVERY_ACTION_MARKERS):
            texts.append(text)
        elif any(marker in text for marker in ("山东", "济南")) and len(text) <= 12:
            texts.append(text)
    return texts


def _normalize_title_prefix(text: str) -> str:
    normalized = clean_text(text)
    changed = True
    while changed and normalized:
        changed = False
        for prefix in TITLE_PREFIX_NOISE:
            if normalized.startswith(prefix):
                normalized = clean_text(normalized[len(prefix) :])
                changed = True
    return normalized


def _strip_title_suffix(text: str) -> str:
    normalized = clean_text(text)
    marker_index = normalized.find(TITLE_SUFFIX_MARKER)
    if marker_index >= 0:
        normalized = clean_text(normalized[:marker_index])
    normalized = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]+$", "", normalized)
    if normalized.endswith("兰"):
        normalized = clean_text(normalized[:-1])
    return normalized


def _is_title_candidate_text(text: str) -> bool:
    clean = clean_text(text)
    if not clean:
        return False
    if clean in SHOP_PLATFORM_BADGES or clean in TITLE_PREFIX_NOISE or clean in TITLE_EXCLUDED_BLOCK_TEXTS:
        return False
    if PRICE_RE.search(clean) or SALES_RE.search(clean):
        return False
    if any(marker in clean for marker in (*SUBSIDY_MARKERS, *SERVICE_MARKERS, *DELIVERY_ACTION_MARKERS)):
        return False
    if TITLE_NOISE_RE.search(clean) or any(marker in clean for marker in TITLE_NEGATIVE_MARKERS):
        return False
    return True


def _candidate_title_from_short_window(blocks: list[OcrBlock]) -> str:
    ordered_blocks = _ordered_blocks(blocks)
    if any(block.band_name == "title_focus" for block in ordered_blocks):
        window_blocks = ordered_blocks
    else:
        window_blocks = [
            block
            for block in ordered_blocks
            if SHORT_SCREEN_TITLE_MIN_TOP <= block.top <= SHORT_SCREEN_TITLE_MAX_TOP
        ]
    if not window_blocks:
        return ""

    delivery_anchor_top = min(
        (
            block.top
            for block in _ordered_blocks(blocks)
            if any(marker in block.text for marker in DELIVERY_ACTION_MARKERS)
            and SHORT_SCREEN_DELIVERY_MIN_TOP <= block.top <= SHORT_SCREEN_DELIVERY_MAX_TOP
        ),
        default=0,
    )

    for index, block in enumerate(window_blocks):
        if TITLE_SUFFIX_MARKER not in block.text:
            continue
        lower_bound = max(SHORT_SCREEN_TITLE_MIN_TOP, block.top - 220)
        title_line_blocks: list[OcrBlock] = []
        for candidate in window_blocks:
            if candidate.top < lower_bound or candidate.bottom > block.bottom + 10:
                continue
            if delivery_anchor_top and candidate.bottom >= delivery_anchor_top:
                continue
            text = clean_text(candidate.text)
            if not _is_title_candidate_text(text):
                continue
            title_line_blocks.append(candidate)
        candidate_text = _normalize_title_prefix(
            _strip_title_suffix("".join(candidate.text for candidate in _ordered_blocks(title_line_blocks)))
        )
        if candidate_text:
            return candidate_text
    return ""


def _candidate_title_from_prefix_fallback(blocks: list[OcrBlock]) -> str:
    ordered_blocks = _ordered_blocks(blocks)
    if any(block.band_name == "title_focus" for block in ordered_blocks):
        window_blocks = ordered_blocks
    else:
        window_blocks = [
            block
            for block in ordered_blocks
            if SHORT_SCREEN_TITLE_MIN_TOP <= block.top <= SHORT_SCREEN_TITLE_MAX_TOP
        ]
    if not window_blocks:
        return ""

    prefix_block = next((block for block in window_blocks if clean_text(block.text) in TITLE_PREFIX_NOISE), None)
    if prefix_block is None:
        return ""

    same_line_blocks = [
        block
        for block in window_blocks
        if abs(block.top - prefix_block.top) <= 18 and block.left > prefix_block.left and _is_title_candidate_text(block.text)
    ]
    next_line_blocks = [
        block
        for block in window_blocks
        if 35 <= (block.top - prefix_block.top) <= 110 and _is_title_candidate_text(block.text)
    ]
    candidate_text = _normalize_title_prefix(
        "".join(block.text for block in [*_ordered_blocks(same_line_blocks), *_ordered_blocks(next_line_blocks)])
    )
    return candidate_text


def _candidate_title_from_suffix_prefix_fallback(blocks: list[OcrBlock]) -> str:
    ordered_blocks = _ordered_blocks(blocks)
    if any(block.band_name == "title_focus" for block in ordered_blocks):
        window_blocks = ordered_blocks
    else:
        window_blocks = [
            block
            for block in ordered_blocks
            if SHORT_SCREEN_TITLE_MIN_TOP <= block.top <= SHORT_SCREEN_TITLE_MAX_TOP
        ]
    for prefix in TITLE_PREFIX_NOISE:
        prefix_block = next((block for block in window_blocks if clean_text(block.text) == prefix), None)
        if prefix_block is None:
            continue
        same_line_before = [
            block
            for block in window_blocks
            if abs(block.top - prefix_block.top) <= 18 and block.left < prefix_block.left and _is_title_candidate_text(block.text)
        ]
        candidate_text = "".join(block.text for block in _ordered_blocks(same_line_before))
        candidate_text = _normalize_title_prefix(candidate_text)
        if candidate_text:
            return candidate_text
    return ""


def _extend_title_from_full_context(
    seed_title: str,
    *,
    title_focus_blocks: list[OcrBlock],
    full_context: list[OcrBlock],
) -> str:
    clean_seed = clean_text(seed_title)
    if not clean_seed:
        return ""
    focus_title_blocks = [
        block
        for block in _ordered_blocks(title_focus_blocks)
        if _is_title_candidate_text(block.text) and clean_text(block.text) not in TITLE_PREFIX_NOISE
    ]
    if not focus_title_blocks:
        return clean_seed
    anchor_top = max(block.top for block in focus_title_blocks)
    next_line_candidates = [
        block
        for block in _ordered_blocks(full_context)
        if 35 <= (block.top - anchor_top) <= 110 and _is_title_candidate_text(block.text)
    ]
    if not next_line_candidates:
        return clean_seed
    next_line_top = min(block.top for block in next_line_candidates)
    next_line_text = "".join(
        block.text
        for block in _ordered_blocks(next_line_candidates)
        if abs(block.top - next_line_top) <= 18 and clean_text(block.text) not in clean_seed
    )
    if not next_line_text:
        return clean_seed
    return clean_seed + clean_text(next_line_text)


def _title_text(
    blocks: list[OcrBlock],
    price_text: str,
    *,
    capture_index: str = "",
    context_blocks: list[OcrBlock] | None = None,
) -> str:
    full_context = _ordered_blocks(context_blocks or blocks)
    title_focus_blocks = [block for block in full_context if block.band_name == "title_focus"]
    if title_focus_blocks:
        focused_title = _candidate_title_from_short_window(title_focus_blocks)
        if focused_title:
            return _extend_title_from_full_context(
                focused_title,
                title_focus_blocks=title_focus_blocks,
                full_context=full_context,
            )
        focused_title = _candidate_title_from_prefix_fallback(title_focus_blocks)
        if focused_title:
            return _extend_title_from_full_context(
                focused_title,
                title_focus_blocks=title_focus_blocks,
                full_context=full_context,
            )
        focused_title = _candidate_title_from_suffix_prefix_fallback(title_focus_blocks)
        if focused_title:
            return _extend_title_from_full_context(
                focused_title,
                title_focus_blocks=title_focus_blocks,
                full_context=full_context,
            )
        return ""
    if clean_text(capture_index) == "01":
        short_window_title = _candidate_title_from_short_window(full_context)
        if short_window_title:
            return short_window_title
        short_window_delivery = any(
            any(marker in block.text for marker in DELIVERY_ACTION_MARKERS)
            and SHORT_SCREEN_DELIVERY_MIN_TOP <= block.top <= SHORT_SCREEN_DELIVERY_MAX_TOP
            for block in full_context
        )
        if short_window_delivery:
            return ""

    filtered_blocks: list[OcrBlock] = []
    for block in _ordered_blocks(blocks):
        text = clean_text(block.text)
        if text in SHOP_PLATFORM_BADGES or text == price_text:
            continue
        if any(marker in text for marker in TITLE_NEGATIVE_MARKERS):
            continue
        if TITLE_NOISE_RE.search(text):
            continue
        if PRICE_RE.search(text) or SALES_RE.search(text):
            continue
        prefix_match = SHOP_NAME_PREFIX_RE.match(text)
        if prefix_match:
            suffix = clean_text(text[prefix_match.end() :])
            if suffix:
                text = suffix
        if SKU_OPTION_RE.search(text) or SKU_COUNT_RE.search(text) or SHOP_FANS_RE.search(text):
            continue
        if any(
            marker in text
            for marker in (*SUBSIDY_MARKERS, *SERVICE_MARKERS, *SHOP_SCORE_MARKERS)
        ):
            continue
        if len(text) >= 6:
            filtered_blocks.append(
                OcrBlock(
                    source_session_id=block.source_session_id,
                    sample_group=block.sample_group,
                    page_type=block.page_type,
                    capture_index=block.capture_index,
                    block_index=block.block_index,
                    text=text,
                    confidence=block.confidence,
                    left=block.left,
                    top=block.top,
                    right=block.right,
                    bottom=block.bottom,
                    screenshot_path=block.screenshot_path,
                    source_detail_image=block.source_detail_image,
                    band_id=block.band_id,
                    band_name=block.band_name,
                    band_top=block.band_top,
                    band_bottom=block.band_bottom,
                )
            )
    if not filtered_blocks:
        return ""

    phrases: list[str] = []
    current_phrase = filtered_blocks[0].text
    current_block = filtered_blocks[0]
    for block in filtered_blocks[1:]:
        same_phrase = block.top - current_block.bottom <= 80 and abs(block.left - current_block.left) <= 120
        if same_phrase:
            current_phrase += block.text
        else:
            phrases.append(current_phrase)
            current_phrase = block.text
        current_block = block
    phrases.append(current_phrase)

    def score(phrase: str) -> tuple[int, int]:
        positive_hits = sum(marker in phrase for marker in TITLE_POSITIVE_MARKERS)
        return (positive_hits, len(phrase))
    best_phrase = max(phrases, key=score)
    if sum(marker in best_phrase for marker in TITLE_POSITIVE_MARKERS) == 0:
        return max(phrases, key=len)
    return best_phrase


def _fragmented_price_text(blocks: list[OcrBlock]) -> str:
    ordered = _ordered_blocks(blocks)
    anchors = [block for block in ordered if "￥" in block.text or "¥" in block.text]
    for anchor in anchors:
        integer_part = ""
        decimal_part = ""
        for candidate in ordered:
            if abs(candidate.top - anchor.top) > 120:
                continue
            text = clean_text(candidate.text)
            if not PRICE_FRAGMENT_RE.match(text):
                continue
            if text.isdigit():
                integer_part = text
            elif text.startswith(".") and text[1:].isdigit():
                decimal_part = text
        anchor_text = clean_text(anchor.text)
        if anchor_text and integer_part:
            price = f"{anchor_text}{integer_part}{decimal_part}"
            if PRICE_RE.search(price):
                return price
    return ""


def _shop_text(blocks: list[OcrBlock]) -> str:
    ordered = _ordered_blocks(blocks)
    shop_candidates = [block for block in ordered if len(block.text) >= 4]
    anchor_blocks = [
        block
        for block in ordered
        if "粉丝" in block.text or any(marker in block.text for marker in ("关注", "回头客", "进店逛逛"))
    ]
    if anchor_blocks:
        anchor_top = min(block.top for block in anchor_blocks)
        anchor_bottom = max(block.bottom for block in anchor_blocks)
        nearby_candidates = [
            block
            for block in shop_candidates
            if block.bottom <= anchor_bottom + 120 and block.top >= anchor_top - 180
        ]
        strong_nearby = [
            block.text
            for block in nearby_candidates
            if SHOP_NAME_RE.match(block.text) and not any(marker in block.text for marker in SHOP_METRIC_MARKERS)
        ]
        if strong_nearby:
            return strong_nearby[0]

    strong_candidates = [
        block.text
        for block in shop_candidates
        if SHOP_NAME_RE.match(block.text) and not any(marker in block.text for marker in SHOP_METRIC_MARKERS)
    ]
    if strong_candidates:
        return strong_candidates[0]

    card_header_candidates = _shop_card_header_candidates(ordered)
    if card_header_candidates:
        return card_header_candidates[0]

    follow_anchor = next((block for block in ordered if "+关注" in block.text or "关注" == clean_text(block.text)), None)
    if follow_anchor is not None:
        nearby_named_blocks = [
            block
            for block in ordered
            if abs(block.top - follow_anchor.top) <= 80
            and block.left < follow_anchor.left
            and not any(marker in block.text for marker in SHOP_METRIC_MARKERS)
            and "粉丝" not in block.text
            and "+" not in block.text
            and len(clean_text(block.text)) >= 3
        ]
        if nearby_named_blocks:
            nearby_named_blocks.sort(key=lambda block: (abs(block.top - follow_anchor.top), block.left))
            return nearby_named_blocks[0].text

    embedded_candidates: list[str] = []
    for block in shop_candidates:
        text = block.text
        if any(marker in text for marker in SHOP_METRIC_MARKERS):
            continue
        match = SHOP_NAME_PREFIX_RE.match(text)
        if match:
            embedded_candidates.append(match.group(1))
    if embedded_candidates:
        return embedded_candidates[0]
    return ""


def _shop_card_header_candidates(blocks: list[OcrBlock]) -> list[str]:
    ordered = _ordered_blocks(blocks)
    if not ordered:
        return []
    action_blocks = [
        block for block in ordered if any(marker in block.text for marker in SHOP_CARD_ACTION_MARKERS)
    ]
    if not action_blocks:
        return []
    anchor = min(action_blocks, key=lambda block: (block.top, block.left))
    header_blocks = [
        block
        for block in ordered
        if anchor.top - 120 <= block.top <= anchor.top + 110
        and block.left < anchor.left
    ]
    candidates: list[str] = []
    for block in header_blocks:
        text = clean_text(block.text)
        if not text or PURE_DIGITS_RE.fullmatch(text):
            continue
        if "粉丝" in text or any(marker in text for marker in SHOP_METRIC_MARKERS):
            continue
        if any(marker in text for marker in SHOP_CARD_HEADER_NOISE_MARKERS):
            continue
        if text in SHOP_PLATFORM_BADGES:
            continue
        candidates.append(text)
    if candidates:
        return candidates
    return []


def _shop_region_blocks(blocks: list[OcrBlock]) -> list[OcrBlock]:
    ordered = _ordered_blocks(blocks)
    if not ordered:
        return []
    anchors = [
        block
        for block in ordered
        if any(marker in block.text for marker in SHOP_REGION_MARKERS)
        or SHOP_FANS_RE.search(block.text)
        or SHOP_NAME_RE.match(block.text)
        or SHOP_NAME_PREFIX_RE.match(block.text)
    ]
    if not anchors:
        return ordered
    lower_shop_anchors = [block for block in anchors if block.band_name == "shop"]
    if lower_shop_anchors:
        anchors = lower_shop_anchors

    clusters: list[list[OcrBlock]] = []
    current_cluster: list[OcrBlock] = []
    for block in anchors:
        if not current_cluster:
            current_cluster = [block]
            continue
        if block.top - current_cluster[-1].bottom <= 260:
            current_cluster.append(block)
            continue
        clusters.append(current_cluster)
        current_cluster = [block]
    if current_cluster:
        clusters.append(current_cluster)

    def cluster_score(cluster: list[OcrBlock]) -> tuple[int, int, int]:
        texts = [block.text for block in cluster]
        score = 0
        if any(SHOP_NAME_RE.match(text) or SHOP_NAME_PREFIX_RE.match(text) for text in texts):
            score += 5
        if any(any(marker in text for marker in ("进店", "全部宝贝")) for text in texts):
            score += 4
        if any(any(marker in text for marker in SHOP_SCORE_MARKERS) for text in texts):
            score += 3
        if any("粉丝" in text for text in texts):
            score += 2
        return (score, max(block.bottom for block in cluster), len(cluster))

    best_cluster = max(clusters, key=cluster_score)
    start = max(0, min(block.top for block in best_cluster) - 160)
    end = max(block.bottom for block in best_cluster) + 220
    return [block for block in ordered if start <= block.top <= end]


def _shop_fans_text(blocks: Iterable[OcrBlock]) -> str:
    def normalize_fans_value(raw_value: str, *, has_wan: bool) -> str:
        value = clean_text(raw_value)
        if not value:
            return ""
        if has_wan:
            return f"{value}万粉丝"
        if "." in value:
            integer_part, fractional_part = value.split(".", 1)
            if len(fractional_part) >= 3:
                return f"{fractional_part[-4:]}粉丝"
            if integer_part.isdigit() and fractional_part.isdigit():
                return f"{integer_part}{fractional_part}粉丝"
        return f"{value}粉丝"

    for block in _ordered_blocks(blocks):
        text = clean_text(block.text)
        if "粉丝" not in text:
            continue
        candidates = [
            re.sub(r"^.*?[★☆]{2,}\d\.\d", "", text),
            re.sub(r"^.*?[★☆]{2,}\d+(?:\.\d+)?", "", text),
            text,
        ]
        for candidate in candidates:
            match = re.search(r"(\d+(?:\.\d+)?万?)粉丝", candidate)
            if match:
                raw_value = match.group(1)
                if raw_value.endswith("万"):
                    return normalize_fans_value(raw_value[:-1], has_wan=True)
                return normalize_fans_value(raw_value, has_wan=False)
    return ""


def _shop_score_text(blocks: Iterable[OcrBlock]) -> str:
    ordered = _ordered_blocks(blocks)
    parts: list[str] = []
    patterns = {
        "宝贝质量": re.compile(r"^宝贝质量\d(?:\.\d)?(?:高|中|低)?$"),
        "物流速度": re.compile(r"^物流速度\d(?:\.\d)?(?:高|中|低)?$"),
        "服务保障": re.compile(r"^服务保障\d(?:\.\d)?(?:高|中|低)?$"),
        "服务态度": re.compile(r"^服务态度\d(?:\.\d)?(?:高|中|低)?$"),
        "店铺评分": re.compile(r"^店铺评分\d(?:\.\d)?(?:高|中|低)?$"),
    }
    for marker in ("宝贝质量", "物流速度", "服务保障", "服务态度", "店铺评分"):
        for block in ordered:
            if marker in block.text:
                text = clean_text(block.text)
                normalized = re.sub(r"\s+", "", text)
                if patterns[marker].fullmatch(normalized):
                    parts.append(text)
                elif marker == "店铺评分":
                    parts.append(text)
                break
    return _join_unique_texts(parts)


def _notes_for_row(row: dict[str, str]) -> str:
    notes: list[str] = []
    if not row["raw_title"]:
        notes.append("missing_title")
    if not row["raw_price_text"]:
        notes.append("missing_price")
    if not row["raw_shop_name"]:
        notes.append("missing_shop")
    return "; ".join(notes)


def merge_detail_group_rows(rows: Iterable[dict[str, str]]) -> dict[str, str]:
    grouped_rows = list(rows)
    if not grouped_rows:
        return {}

    base = dict(grouped_rows[0])
    merge_fields = [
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
    ]

    for field in merge_fields:
        if field == "raw_title":
            base[field] = clean_text(base.get(field, ""))
            continue
        best_value = clean_text(base.get(field, ""))
        for row in grouped_rows[1:]:
            candidate = clean_text(row.get(field, ""))
            if candidate and len(candidate) > len(best_value):
                best_value = candidate
        base[field] = best_value

    base["top_source_text"] = _join_unique_texts(row.get("top_source_text", "") for row in grouped_rows)
    base["notes"] = _notes_for_row(base)
    return base


def extract_detail_top_record(
    record: ScreenshotManifestRecord,
    blocks: Iterable[OcrBlock],
    *,
    ocr_path: str,
) -> dict[str, str]:
    top_blocks = _top_blocks(blocks)
    hero_blocks = top_blocks
    title_price_blocks = blocks_for_band(top_blocks, "title_price", source_detail_image=record.relative_path)
    service_blocks = blocks_for_band(top_blocks, "service", source_detail_image=record.relative_path)
    sku_blocks = blocks_for_band(top_blocks, "sku", source_detail_image=record.relative_path)
    shop_blocks = blocks_for_band(blocks, "shop", source_detail_image=record.relative_path)
    shop_candidate_blocks = _ordered_blocks([*sku_blocks, *shop_blocks])
    shop_region_blocks = _shop_region_blocks(shop_candidate_blocks)

    title_candidate = _title_text(
        hero_blocks,
        "",
        capture_index=record.capture_index,
        context_blocks=_ordered_blocks(blocks),
    )
    price_text = _first_nonempty(
        _first_matching_text(hero_blocks, PRICE_RE),
        _fragmented_price_text(hero_blocks),
    )
    row = {
        "brand_slug": record.brand_slug,
        "brand_name": record.brand_name,
        "platform": PLATFORM,
        "source_session_id": record.source_batch,
        "sample_group": record.sample_group,
        "screenshot_file": record.file_name,
        "screenshot_path": record.relative_path,
        "ocr_path": ocr_path,
        "raw_title": title_candidate,
        "raw_shop_platform_badge": _first_nonempty(_shop_platform_badge(hero_blocks), _shop_platform_badge(shop_region_blocks)),
        "raw_price_text": price_text,
        "raw_subsidy_text": _join_unique_texts(
            text
            for text in (
                _texts_containing(hero_blocks, SUBSIDY_MARKERS)
            )
            if text != price_text
        ),
        "raw_sales_text": _first_matching_text(hero_blocks, SALES_RE),
        "raw_delivery_text": _join_unique_texts(_delivery_texts(service_blocks) + _delivery_texts(shop_blocks)),
        "raw_sku_options_text": _join_unique_texts(_sku_option_texts(sku_blocks) + _sku_option_texts(shop_blocks)),
        "raw_sku_option_count_text": _first_nonempty(_sku_count_text(sku_blocks), _sku_count_text(shop_blocks)),
        "raw_shop_name": _shop_text(shop_region_blocks),
        "raw_shop_fans_text": _shop_fans_text(shop_region_blocks),
        "raw_shop_score_text": _shop_score_text(shop_region_blocks),
        "raw_shop_product_quality_text": _first_text_containing(shop_region_blocks, ("宝贝质量",)),
        "raw_shop_logistics_speed_text": _first_text_containing(shop_region_blocks, ("物流速度",)),
        "raw_shop_service_score_text": _first_text_containing(shop_region_blocks, ("服务保障", "服务态度")),
        "raw_shop_service_guarantee_text": _first_text_containing(shop_region_blocks, ("服务保障",)),
        "raw_service_text": _join_unique_texts(_texts_containing(service_blocks, SERVICE_MARKERS) + _texts_containing(shop_blocks, SERVICE_MARKERS)),
        "top_source_text": _join_unique_texts(block.text for block in top_blocks),
        "parser_version": PARSER_VERSION,
        "notes": "",
    }
    row["notes"] = _notes_for_row(row)
    return row


def ocr_block_to_record(block: OcrBlock) -> dict[str, object]:
    band = _band_for_block(block)
    record = asdict(block)
    record["source_detail_image"] = block.source_detail_image or block.screenshot_path
    record["band_id"] = band.band_index if band is not None else 0
    record["band_name"] = band.band_name if band is not None else ""
    record["band_top"] = band.band_top if band is not None else 0
    record["band_bottom"] = band.band_bottom if band is not None else 0
    record["bounds"] = block.bounds
    record["center_x"] = block.center_x
    record["center_y"] = block.center_y
    return record


def _write_per_screen_ocr_text(output_dir: Path, blocks: Iterable[OcrBlock]) -> None:
    by_group: dict[str, list[OcrBlock]] = {}
    for block in blocks:
        by_group.setdefault(block.sample_group, []).append(block)
    for sample_group, group_blocks in by_group.items():
        text_path = output_dir / "screens" / sample_group / "ocr.txt"
        text_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [block.text for block in _ordered_blocks(group_blocks)]
        text_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _write_band_ocr_texts(output_dir: Path, band_artifacts: Iterable[DetailBandArtifact]) -> None:
    for artifact in band_artifacts:
        artifact.ocr_path.parent.mkdir(parents=True, exist_ok=True)
        artifact.ocr_path.write_text(artifact.ocr_text, encoding="utf-8")


def write_ocr_outputs(
    *,
    output_dir: Path,
    ocr_blocks: Iterable[OcrBlock],
    detail_rows: Iterable[dict[str, str]],
    metadata: dict[str, object],
    band_artifacts: Iterable[DetailBandArtifact] | None = None,
) -> OcrOutputPaths:
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    blocks = list(ocr_blocks)
    rows = list(detail_rows)

    blocks_csv = output_dir / "ocr_text_by_screenshot.csv"
    detail_csv = output_dir / "taobao_detail_top_raw_ocr.csv"
    metadata_json = output_dir / "metadata.json"

    with blocks_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OCR_BLOCK_COLUMNS)
        writer.writeheader()
        for block in blocks:
            record = ocr_block_to_record(block)
            writer.writerow({column: record.get(column, "") for column in OCR_BLOCK_COLUMNS})

    with detail_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=DETAIL_TOP_COLUMNS)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in DETAIL_TOP_COLUMNS})

    artifacts = list(band_artifacts or [])
    if artifacts:
        _write_band_ocr_texts(output_dir, artifacts)
    _write_per_screen_ocr_text(output_dir, blocks)
    metadata_json.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return OcrOutputPaths(blocks_csv=blocks_csv, detail_csv=detail_csv, metadata_json=metadata_json)
