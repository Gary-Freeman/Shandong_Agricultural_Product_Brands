from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import re
from typing import Iterable
from zoneinfo import ZoneInfo


PARSER_VERSION = "pdd_comments_manual_v1"

COMMENT_RAW_COLUMNS = [
    "target_id",
    "brand_slug",
    "platform",
    "comment_session_id",
    "capture_index",
    "comment_index",
    "capture_time",
    "comment_text",
    "comment_time_text",
    "comment_sku_text",
    "comment_extra_text",
    "screenshot_path",
    "xml_path",
    "ui_text_nodes_path",
    "parser_version",
    "notes",
]

NAVIGATION_TEXTS = {
    "首页",
    "搜索",
    "购物车",
    "个人中心",
    "客服",
    "分享",
    "收藏",
    "商品评价",
    "评价",
    "评论",
    "详情",
    "推荐",
}
DATE_RE = re.compile(r"20\d{2}[-./年]\d{1,2}[-./月]\d{1,2}")
SKU_MARKERS = ("规格", "已选", "颜色", "口味", "套餐", "型号", "净含量")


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


def is_navigation_text(text: str) -> bool:
    return text in NAVIGATION_TEXTS or text.startswith("商品评价") or text.startswith("全部评价")


def is_date_text(text: str) -> bool:
    return bool(DATE_RE.search(text))


def is_sku_text(text: str) -> bool:
    return any(text.startswith(marker) for marker in SKU_MARKERS)


def is_comment_text(text: str) -> bool:
    if len(text) < 8:
        return False
    if is_navigation_text(text) or is_date_text(text) or is_sku_text(text):
        return False
    return True


def _base_row(
    *,
    target_id: str,
    brand_slug: str,
    comment_session_id: str,
    capture_index: int | str,
    capture_time: str,
    screenshot_path: str,
    xml_path: str,
    ui_text_nodes_path: str,
    notes: str,
) -> dict[str, str]:
    row = {column: "" for column in COMMENT_RAW_COLUMNS}
    row.update(
        {
            "target_id": target_id,
            "brand_slug": brand_slug,
            "platform": "pinduoduo",
            "comment_session_id": comment_session_id,
            "capture_index": str(capture_index),
            "capture_time": capture_time,
            "screenshot_path": screenshot_path,
            "xml_path": xml_path,
            "ui_text_nodes_path": ui_text_nodes_path,
            "parser_version": PARSER_VERSION,
            "notes": notes,
        }
    )
    return row


def extract_visible_comment_rows(
    texts: Iterable[object],
    *,
    target_id: str = "",
    brand_slug: str = "",
    comment_session_id: str = "",
    capture_index: int | str = 1,
    capture_time: str = "",
    screenshot_path: str = "",
    xml_path: str = "",
    ui_text_nodes_path: str = "",
    notes: str = "",
) -> list[dict[str, str]]:
    normalized = [clean_text(text) for text in texts]
    normalized = [text for text in normalized if text]
    capture_time = capture_time or current_capture_time()
    rows: list[dict[str, str]] = []
    pending_time = ""
    pending_sku = ""

    for text in normalized:
        if is_navigation_text(text):
            continue
        if is_date_text(text):
            if rows and not rows[-1]["comment_time_text"]:
                rows[-1]["comment_time_text"] = text
            else:
                pending_time = text
            continue
        if is_sku_text(text):
            if rows and not rows[-1]["comment_sku_text"]:
                rows[-1]["comment_sku_text"] = text
            else:
                pending_sku = text
            continue
        if not is_comment_text(text):
            if rows and not rows[-1]["comment_extra_text"]:
                rows[-1]["comment_extra_text"] = text
            continue

        row = _base_row(
            target_id=target_id,
            brand_slug=brand_slug,
            comment_session_id=comment_session_id,
            capture_index=capture_index,
            capture_time=capture_time,
            screenshot_path=screenshot_path,
            xml_path=xml_path,
            ui_text_nodes_path=ui_text_nodes_path,
            notes=notes,
        )
        row["comment_index"] = str(len(rows) + 1)
        row["comment_text"] = text
        row["comment_time_text"] = pending_time
        row["comment_sku_text"] = pending_sku
        rows.append(row)
        pending_time = ""
        pending_sku = ""

    return rows


def build_comment_rows(
    *,
    target_id: str,
    brand_slug: str,
    session,
    captured,
    notes: str = "",
) -> list[dict[str, str]]:
    return extract_visible_comment_rows(
        [node.text for node in captured.text_nodes],
        target_id=target_id,
        brand_slug=brand_slug,
        comment_session_id=session.session_id,
        capture_index=captured.capture_index,
        capture_time=current_capture_time(),
        screenshot_path=str(captured.screenshot_path),
        xml_path=str(captured.xml_path),
        ui_text_nodes_path=str(captured.ui_text_nodes_path),
        notes=notes,
    )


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
    return {column: "" if row.get(column) is None else str(row.get(column, "")) for column in COMMENT_RAW_COLUMNS}


def _dedup_rows(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, str, str, str]] = set()
    deduped: list[dict[str, str]] = []
    for row in rows:
        key = (
            row.get("target_id", ""),
            row.get("comment_session_id", ""),
            row.get("capture_index", ""),
            row.get("comment_index", ""),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped


def _write_rows(path: Path, rows: list[dict[str, str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COMMENT_RAW_COLUMNS)
        writer.writeheader()
        writer.writerows([{column: row.get(column, "") for column in COMMENT_RAW_COLUMNS} for row in rows])
    return path


def _append_rows(path: Path, rows: Iterable[dict[str, object]]) -> Path:
    existing_rows = _read_csv_rows(path)
    combined_rows = existing_rows + [_normalize_row(row) for row in rows]
    return _write_rows(path, _dedup_rows(combined_rows))


def write_comment_rows(
    session_csv_path: Path,
    brand_raw_csv_path: Path,
    rows: Iterable[dict[str, object]],
) -> tuple[Path, Path]:
    normalized_rows = [_normalize_row(row) for row in rows]
    session_path = _append_rows(Path(session_csv_path), normalized_rows)
    brand_path = _append_rows(Path(brand_raw_csv_path), normalized_rows)
    return session_path, brand_path
