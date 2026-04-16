from __future__ import annotations

from dataclasses import asdict, dataclass
import re
import xml.etree.ElementTree as ET
from typing import Iterable


PARSER_VERSION = "pdd_listing_xml_v1"
TITLE_RESOURCE_ID = "com.xunmeng.pinduoduo:id/tv_title"

_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")
_PRICE_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_HEAT_MARKERS = ("人下单", "已拼", "已抢", "全店总售")
_SERVICE_MARKERS = ("先用后付", "坏了包赔", "限购", "限1件", "立减")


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


def _classify_sections(nodes: list[TextNode]) -> tuple[str, str, str]:
    price_prefixes: list[str] = []
    price_symbols: list[str] = []
    price_amounts: list[str] = []
    heat_parts: list[str] = []
    service_parts: list[str] = []

    for node in sorted(nodes, key=lambda item: (item.top, item.left)):
        text = node.text
        if text in {"券后", "券后价"}:
            if text not in price_prefixes:
                price_prefixes.append(text)
            continue
        if text in {"¥", "￥"}:
            if text not in price_symbols:
                price_symbols.append(text)
            continue
        if _PRICE_NUMBER_RE.fullmatch(text):
            if text not in price_amounts:
                price_amounts.append(text)
            continue
        if any(marker in text for marker in _HEAT_MARKERS):
            if text not in heat_parts:
                heat_parts.append(text)
            continue
        if any(marker in text for marker in _SERVICE_MARKERS):
            if text not in service_parts:
                service_parts.append(text)

    price_text = " ".join([*price_prefixes, *price_symbols, *price_amounts]).strip()
    heat_text = " | ".join(heat_parts).strip()
    service_text = " | ".join(service_parts).strip()

    return price_text, heat_text, service_text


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
    title_nodes = [
        node
        for node in ordered_nodes
        if node.resource_id == TITLE_RESOURCE_ID and node.bottom > 300
    ]
    title_nodes.sort(key=lambda node: (node.top, node.left))

    cards: list[dict[str, object]] = []
    for card_index, title_node in enumerate(title_nodes):
        related = [node for node in ordered_nodes if _same_card(title_node, node)]
        price_text, heat_text, service_text = _classify_sections(related)
        card_nodes = [title_node, *related]
        left = min(node.left for node in card_nodes)
        top = min(node.top for node in card_nodes)
        right = max(node.right for node in card_nodes)
        bottom = max(node.bottom for node in card_nodes)
        source_text = " | ".join(node.text for node in sorted(card_nodes, key=lambda item: (item.top, item.left)))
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
                "title_bounds": (title_node.left, title_node.top, title_node.right, title_node.bottom),
                "card_bounds": (left, top, right, bottom),
                "screenshot_path": screenshot_path,
                "xml_path": xml_path,
                "ocr_path": ocr_path,
                "capture_time": capture_time,
                "parser_version": PARSER_VERSION,
                "notes": "",
            }
        )
    return cards
