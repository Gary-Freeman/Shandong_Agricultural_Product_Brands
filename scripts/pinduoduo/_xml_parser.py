from __future__ import annotations

from dataclasses import asdict, dataclass
import re
import xml.etree.ElementTree as ET
from typing import Iterable


PARSER_VERSION = "pdd_listing_xml_v1"
TITLE_RESOURCE_ID = "com.xunmeng.pinduoduo:id/tv_title"

_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_PRICE_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_PRICE_PREFIXES = ("\u5238\u540e\u4ef7", "\u5238\u540e")
_PRICE_SYMBOLS = ("\u00a5", "\uffe5")
_HEAT_MARKERS = ("\u4eba\u4e0b\u5355", "\u5df2\u62fc", "\u5df2\u62a2", "\u5168\u5e97\u603b\u552e")
_SERVICE_MARKERS = ("\u5148\u7528\u540e\u4ed8", "\u574f\u4e86\u5305\u8d54", "\u9650\u8d2d", "\u96501\u4ef6", "\u7acb\u51cf")
_LIMIT_ONE_PREFIX = "\u96501\u4ef6"


@dataclass(frozen=True, slots=True)
class TextNode:
    text: str
    class_name: str
    resource_id: str
    bounds: str
    left: int
    top: int
    right: int
    bottom: int

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2


def clean_text(value: str | None) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def parse_bounds(bounds: str) -> tuple[int, int, int, int]:
    match = _BOUNDS_RE.fullmatch(bounds.strip())
    if not match:
        raise ValueError(f"Invalid bounds: {bounds!r}")
    return tuple(int(part) for part in match.groups())  # type: ignore[return-value]


def _node_from_element(element: ET.Element) -> TextNode | None:
    text = clean_text(element.attrib.get("text"))
    if not text:
        return None
    bounds = element.attrib.get("bounds", "")
    left, top, right, bottom = parse_bounds(bounds) if bounds else (0, 0, 0, 0)
    return TextNode(
        text=text,
        class_name=element.attrib.get("class", ""),
        resource_id=element.attrib.get("resource-id", ""),
        bounds=bounds,
        left=left,
        top=top,
        right=right,
        bottom=bottom,
    )


def extract_text_nodes(xml_text: str) -> list[TextNode]:
    root = ET.fromstring(xml_text)
    nodes: list[TextNode] = []
    for element in root.iter():
        node = _node_from_element(element)
        if node is not None:
            nodes.append(node)
    return nodes


def text_nodes_to_records(nodes: Iterable[TextNode]) -> list[dict[str, object]]:
    return [asdict(node) | {"center_x": node.center_x} for node in nodes]


def _same_card(title: TextNode, node: TextNode) -> bool:
    if node.top <= title.bottom:
        return False
    if node.top - title.bottom > 140:
        return False
    x_padding = 40
    return node.left >= title.left - x_padding and node.right <= title.right + x_padding


def _is_limit_one_price(text: str) -> bool:
    if not text.startswith(_LIMIT_ONE_PREFIX):
        return False
    remainder = text[len(_LIMIT_ONE_PREFIX) :].strip()
    if not remainder:
        return False
    return any(symbol in remainder for symbol in _PRICE_SYMBOLS) or bool(_PRICE_NUMBER_RE.search(remainder))


def _extract_price_amount(text: str, prefix: str = "") -> str:
    if prefix:
        remainder = text[len(prefix) :]
        amount_match = _PRICE_NUMBER_RE.search(remainder)
        if amount_match:
            return amount_match.group(0)
    amount_match = re.search(r"[¥￥]\s*(\d+(?:\.\d+)?)", text)
    if amount_match:
        return amount_match.group(1)
    bare_amount = _PRICE_NUMBER_RE.fullmatch(text)
    if bare_amount:
        return bare_amount.group(0)
    return ""


def _classify_sections(nodes: list[TextNode]) -> tuple[str, str, str]:
    price_prefixes: list[str] = []
    price_symbol = ""
    price_amount = ""
    heat_parts: list[str] = []
    service_parts: list[str] = []

    for node in sorted(nodes, key=lambda item: (item.top, item.left)):
        text = node.text
        matched_prefix = next((prefix for prefix in _PRICE_PREFIXES if prefix in text), "")
        has_symbol = any(symbol in text for symbol in _PRICE_SYMBOLS)
        bare_amount = _PRICE_NUMBER_RE.fullmatch(text)
        is_limit_one_price = _is_limit_one_price(text)
        heat_markers = [marker for marker in _HEAT_MARKERS if marker in text]
        service_markers = [marker for marker in _SERVICE_MARKERS if marker in text]

        if matched_prefix or has_symbol or bare_amount or is_limit_one_price:
            if matched_prefix and matched_prefix not in price_prefixes:
                price_prefixes.append(matched_prefix)
            if is_limit_one_price and _LIMIT_ONE_PREFIX not in price_prefixes:
                price_prefixes.append(_LIMIT_ONE_PREFIX)
            if has_symbol:
                price_symbol = "\u00a5"
            amount = _extract_price_amount(
                text,
                matched_prefix if matched_prefix else (_LIMIT_ONE_PREFIX if is_limit_one_price else ""),
            )
            if amount:
                price_amount = amount

        if heat_markers and text not in heat_parts:
            heat_parts.append(text)

        if service_markers:
            for marker in service_markers:
                if marker not in service_parts:
                    service_parts.append(marker if (matched_prefix or has_symbol or bare_amount or is_limit_one_price) else text)

    price_parts = [*price_prefixes]
    if price_symbol:
        price_parts.append(price_symbol)
    if price_amount:
        price_parts.append(price_amount)
    price_text = " ".join(price_parts).strip()
    heat_text = " | ".join(heat_parts).strip()
    service_text = " | ".join(service_parts).strip()
    return price_text, heat_text, service_text


def _bounds_to_string(left: int, top: int, right: int, bottom: int) -> str:
    return f"[{left},{top}][{right},{bottom}]"


def extract_listing_cards(
    nodes: Iterable[TextNode],
    *,
    brand_slug: str,
    search_keyword: str,
    session_id: str,
    screen_index: int,
    screenshot_path: str,
    xml_path: str,
    capture_time: str,
    ocr_path: str = "",
) -> list[dict[str, object]]:
    ordered_nodes = list(nodes)
    title_nodes = [node for node in ordered_nodes if node.resource_id == TITLE_RESOURCE_ID]
    title_nodes.sort(key=lambda node: (node.top, node.left))

    cards: list[dict[str, object]] = []
    for card_index, title_node in enumerate(title_nodes, start=1):
        related = [node for node in ordered_nodes if _same_card(title_node, node)]
        price_text, heat_text, service_text = _classify_sections(related)
        card_nodes = [title_node, *related]
        left = min(node.left for node in card_nodes)
        top = min(node.top for node in card_nodes)
        right = max(node.right for node in card_nodes)
        bottom = max(node.bottom for node in card_nodes)
        source_text = " | ".join(
            node.text for node in sorted(card_nodes, key=lambda item: (item.top, item.left))
        )
        cards.append(
            {
                "brand_slug": brand_slug,
                "platform": "pinduoduo",
                "search_keyword": search_keyword,
                "session_id": session_id,
                "screen_index": screen_index,
                "card_index": card_index,
                "raw_title": title_node.text,
                "raw_price_text": price_text,
                "raw_heat_text": heat_text,
                "raw_service_text": service_text,
                "source_text": source_text,
                "title_bounds": title_node.bounds,
                "card_bounds": _bounds_to_string(left, top, right, bottom),
                "screenshot_path": screenshot_path,
                "xml_path": xml_path,
                "ocr_path": ocr_path,
                "capture_time": capture_time,
                "parser_version": PARSER_VERSION,
                "notes": "",
            }
        )
    return cards
