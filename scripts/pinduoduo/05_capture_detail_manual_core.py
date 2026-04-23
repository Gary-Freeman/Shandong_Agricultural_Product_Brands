from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import re
from typing import Iterable
from zoneinfo import ZoneInfo


PARSER_VERSION = "pdd_detail_manual_v1"

DETAIL_RAW_COLUMNS = [
    "target_id",
    "brand_slug",
    "platform",
    "detail_session_id",
    "capture_index",
    "capture_time",
    "detail_title",
    "detail_price_text",
    "detail_seller_text",
    "detail_origin_text",
    "detail_sales_text",
    "detail_service_text",
    "detail_spec_text",
    "detail_comment_summary_text",
    "detail_all_text",
    "source_text_node_count",
    "screenshot_path",
    "xml_path",
    "ui_text_nodes_path",
    "parser_version",
    "notes",
]

DETAIL_FIELD_COLUMNS = [
    "detail_title",
    "detail_price_text",
    "detail_seller_text",
    "detail_origin_text",
    "detail_sales_text",
    "detail_service_text",
    "detail_spec_text",
    "detail_comment_summary_text",
    "detail_all_text",
    "source_text_node_count",
]

_PRICE_RE = re.compile(r"(?:券后\s*)?[￥¥]\s*\d+(?:\.\d+)?|(?:券后价?|到手价|现价|售价|价格)\s*\d+(?:\.\d+)?")
_PRICE_SYMBOLS = ("¥", "￥")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_NAV_TEXTS = {
    "首页",
    "搜索",
    "购物车",
    "个人中心",
    "客服",
    "分享",
    "收藏",
    "店铺",
    "商品",
    "评价",
    "详情",
    "推荐",
}
_EXPLICIT_ORIGIN_MARKERS = ("产地", "发货", "直发", "原产", "所在地")
_GEO_MARKERS = (
    "山东",
    "枣庄",
    "滕州",
    "峄城",
    "青岛",
    "黄岛",
    "济南",
    "章丘",
    "淄博",
    "博山",
    "莱芜",
)
_PRODUCT_TITLE_MARKERS = (
    "土豆",
    "马铃薯",
    "黄皮",
    "黄心",
    "新鲜",
    "现挖",
    "农家",
    "自种",
    "石榴",
    "猕猴桃",
    "蓝莓",
    "大葱",
    "黑猪",
)
_PROMO_TITLE_MARKERS = (
    "大促",
    "直降",
    "立减",
    "补贴",
    "限时",
    "券后",
    "免拼",
    "即将卖完",
)
_SELLER_MARKERS = ("店", "旗舰店", "专营店", "企业店", "官方店", "农场", "合作社")
_SALES_MARKERS = ("已拼", "人拼", "想拼", "人想拼", "已售", "销量", "付款", "人下单", "全店总售", "件已售")
_SERVICE_MARKERS = ("生鲜安心购", "退货包运费", "坏了包赔", "缺重包退", "包邮", "极速退款", "先用后付", "假一赔", "七天无理由")
_SPEC_MARKERS = ("规格", "净含量", "重量", "斤", "kg", "KG", "公斤", "袋装", "箱装", "单果", "套餐")
_COMMENT_MARKERS = ("评价", "评论", "好评", "追评")


def current_capture_time() -> str:
    try:
        tz = ZoneInfo("Asia/Shanghai")
    except Exception:
        tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def clean_text(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).replace("\u3000", " ")).strip()


def _contains_any(text: str, markers: Iterable[str]) -> bool:
    return any(marker in text for marker in markers)


def _looks_like_price(text: str) -> bool:
    return bool(_PRICE_RE.search(text))


def _looks_like_number(text: str) -> bool:
    return bool(_NUMBER_RE.fullmatch(text))


def _looks_like_seller(text: str) -> bool:
    return _contains_any(text, _SELLER_MARKERS)


def _first_text(texts: list[str], predicate) -> str:
    for text in texts:
        if predicate(text):
            return text
    return ""


def _looks_like_title(text: str) -> bool:
    if len(text) < 6:
        return False
    if text in _NAV_TEXTS:
        return False
    if _looks_like_price(text):
        return False
    if _looks_like_seller(text):
        return False
    if _contains_any(text, _PROMO_TITLE_MARKERS):
        return False
    if _contains_any(text, (*_EXPLICIT_ORIGIN_MARKERS, *_SALES_MARKERS, *_SERVICE_MARKERS, *_SPEC_MARKERS, *_COMMENT_MARKERS)):
        return False
    return True


def _compose_price(texts: list[str]) -> str:
    for index, text in enumerate(texts):
        if _looks_like_price(text):
            return text
        if text in _PRICE_SYMBOLS and index + 1 < len(texts) and _looks_like_number(texts[index + 1]):
            return f"{text} {texts[index + 1]}"
    return ""


def _looks_like_product_title_line(text: str) -> bool:
    if not _looks_like_title(text):
        return False
    return _contains_any(text, _PRODUCT_TITLE_MARKERS) or _contains_any(text, _GEO_MARKERS)


def _looks_like_title_continuation(text: str) -> bool:
    if not _looks_like_title(text):
        return False
    return len(text) >= 4


def _extract_title(texts: list[str]) -> str:
    for index, text in enumerate(texts):
        if not _looks_like_product_title_line(text):
            continue
        title_parts = [text]
        for next_text in texts[index + 1 :]:
            if _looks_like_title_continuation(next_text):
                title_parts.append(next_text)
                continue
            break
        return "".join(title_parts)
    return _first_text(texts, _looks_like_title)


def extract_detail_fields(texts: Iterable[object]) -> dict[str, str]:
    normalized = [clean_text(text) for text in texts]
    normalized = [text for text in normalized if text]

    title = _extract_title(normalized)
    price = _compose_price(normalized)
    seller = _first_text(normalized, _looks_like_seller)
    sales = _first_text(normalized, lambda text: _contains_any(text, _SALES_MARKERS))
    service = _first_text(normalized, lambda text: _contains_any(text, _SERVICE_MARKERS))
    spec = _first_text(normalized, lambda text: _contains_any(text, _SPEC_MARKERS))
    comment_summary = _first_text(normalized, lambda text: _contains_any(text, _COMMENT_MARKERS))

    explicit_origin = _first_text(normalized, lambda text: _contains_any(text, _EXPLICIT_ORIGIN_MARKERS))
    geo_origin = _first_text(
        normalized,
        lambda text: text != title and _contains_any(text, _GEO_MARKERS),
    )
    origin = explicit_origin or geo_origin

    fields = {column: "" for column in DETAIL_FIELD_COLUMNS}
    fields.update(
        {
            "detail_title": title,
            "detail_price_text": price,
            "detail_seller_text": seller,
            "detail_origin_text": origin,
            "detail_sales_text": sales,
            "detail_service_text": service,
            "detail_spec_text": spec,
            "detail_comment_summary_text": comment_summary,
            "detail_all_text": " | ".join(normalized),
            "source_text_node_count": str(len(normalized)),
        }
    )
    return fields


def build_detail_row(
    *,
    target_id: str,
    brand_slug: str,
    session,
    captured,
    notes: str = "",
) -> dict[str, str]:
    fields = extract_detail_fields(node.text for node in captured.text_nodes)
    row = {column: "" for column in DETAIL_RAW_COLUMNS}
    row.update(fields)
    row.update(
        {
            "target_id": target_id,
            "brand_slug": brand_slug,
            "platform": "pinduoduo",
            "detail_session_id": session.session_id,
            "capture_index": str(captured.capture_index),
            "capture_time": current_capture_time(),
            "screenshot_path": str(captured.screenshot_path),
            "xml_path": str(captured.xml_path),
            "ui_text_nodes_path": str(captured.ui_text_nodes_path),
            "parser_version": PARSER_VERSION,
            "notes": notes,
        }
    )
    return row


def _read_csv_rows(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []

    raw_bytes = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
        reader = csv.DictReader(io.StringIO(text))
        return [{key: str(value) if value is not None else "" for key, value in row.items()} for row in reader]
    raise UnicodeDecodeError("csv", raw_bytes, 0, len(raw_bytes), "unable to decode CSV")


def _normalize_row(row: dict[str, object]) -> dict[str, str]:
    return {column: "" if row.get(column) is None else str(row.get(column, "")) for column in DETAIL_RAW_COLUMNS}


def _dedup_rows(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str, str]] = set()
    deduped: list[dict[str, str]] = []
    for row in rows:
        key = (
            row.get("target_id", ""),
            row.get("detail_session_id", ""),
            row.get("capture_index", ""),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped


def _write_rows(path: Path, rows: list[dict[str, str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=DETAIL_RAW_COLUMNS)
        writer.writeheader()
        writer.writerows([{column: row.get(column, "") for column in DETAIL_RAW_COLUMNS} for row in rows])
    return path


def _append_rows(path: Path, rows: Iterable[dict[str, object]]) -> Path:
    existing_rows = _read_csv_rows(path)
    combined_rows = existing_rows + [_normalize_row(row) for row in rows]
    return _write_rows(path, _dedup_rows(combined_rows))


def write_detail_rows(session, rows: Iterable[dict[str, object]]) -> tuple[Path, Path]:
    normalized_rows = [_normalize_row(row) for row in rows]
    session_path = _append_rows(session.session_csv_path, normalized_rows)
    brand_path = _append_rows(session.brand_raw_csv_path, normalized_rows)
    return session_path, brand_path
