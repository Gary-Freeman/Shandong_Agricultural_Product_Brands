from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import csv
import json
from typing import Iterable
from zoneinfo import ZoneInfo

from scripts.pinduoduo._xml_parser import TextNode, text_nodes_to_records


OUTPUT_COLUMNS = [
    "brand_slug",
    "platform",
    "search_keyword",
    "session_id",
    "screen_index",
    "card_index",
    "raw_title",
    "raw_price_text",
    "raw_heat_text",
    "raw_service_text",
    "source_text",
    "title_bounds",
    "card_bounds",
    "screenshot_path",
    "xml_path",
    "ocr_path",
    "capture_time",
    "parser_version",
    "notes",
]

DEDUP_COLUMNS = ["session_id", "screen_index", "card_index", "raw_title"]
SCREEN_TEXT_NODE_COLUMNS = [
    "text",
    "class_name",
    "resource_id",
    "bounds",
    "left",
    "top",
    "right",
    "bottom",
    "center_x",
]


@dataclass(frozen=True, slots=True)
class ListingCaptureSession:
    repo_root: Path
    brand_slug: str
    search_keyword: str
    session_id: str
    root: Path
    screens_root: Path
    session_csv_path: Path
    brand_raw_csv_path: Path


def current_session_stamp() -> str:
    try:
        tz = ZoneInfo("Asia/Shanghai")
    except Exception:
        tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).strftime("%Y%m%d_%H%M%S")


def _session_root(repo_root: Path, brand_slug: str, session_id: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "01_raw"
        / "sessions"
        / session_id
    )


def _brand_raw_csv_path(repo_root: Path, brand_slug: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "01_raw"
        / "pinduoduo_listings_raw.csv"
    )


def _allocate_session_identity(repo_root: Path, brand_slug: str, stamp_text: str) -> tuple[str, Path]:
    for attempt in range(1, 1000):
        suffix = "" if attempt == 1 else f"_{attempt:02d}"
        session_id = f"{stamp_text}_{brand_slug}{suffix}"
        root = _session_root(repo_root, brand_slug, session_id)
        if root.exists():
            continue
        try:
            root.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            continue
        return session_id, root
    raise RuntimeError("Unable to allocate a unique pinduoduo listing session directory")


def create_session(
    *,
    repo_root: Path,
    brand_slug: str,
    search_keyword: str,
    device: str,
    adb_path: str,
    now_text: str | None = None,
    ocr_enabled: bool = False,
    charles_session_path: str = "",
    network_capture_notes: str = "",
) -> ListingCaptureSession:
    session_id, root = _allocate_session_identity(repo_root, brand_slug, now_text or current_session_stamp())
    screens_root = root / "screens"
    session_csv_path = root / "pinduoduo_listings_raw_session.csv"
    brand_raw_csv_path = _brand_raw_csv_path(repo_root, brand_slug)

    screens_root.mkdir(parents=True, exist_ok=True)

    metadata = {
        "brand_slug": brand_slug,
        "platform": "pinduoduo",
        "search_keyword": search_keyword,
        "session_id": session_id,
        "device": device,
        "adb_path": adb_path,
        "ocr_enabled": ocr_enabled,
        "charles_session_path": charles_session_path,
        "network_capture_notes": network_capture_notes,
    }
    (root / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return ListingCaptureSession(
        repo_root=Path(repo_root),
        brand_slug=brand_slug,
        search_keyword=search_keyword,
        session_id=session_id,
        root=root,
        screens_root=screens_root,
        session_csv_path=session_csv_path,
        brand_raw_csv_path=brand_raw_csv_path,
    )


def screen_dir(session: ListingCaptureSession, screen_index: int) -> Path:
    return session.screens_root / f"{screen_index:04d}"


def _records_from_nodes(nodes: Iterable[TextNode]) -> list[dict[str, str]]:
    records = text_nodes_to_records(nodes)
    normalized: list[dict[str, str]] = []
    for record in records:
        normalized.append(
            {
                "text": str(record.get("text", "")),
                "class_name": str(record.get("class_name", "")),
                "resource_id": str(record.get("resource_id", "")),
                "bounds": str(record.get("bounds", "")),
                "left": str(record.get("left", "")),
                "top": str(record.get("top", "")),
                "right": str(record.get("right", "")),
                "bottom": str(record.get("bottom", "")),
                "center_x": str(record.get("center_x", "")),
            }
        )
    return normalized


def write_screen_text_nodes(
    session: ListingCaptureSession,
    *,
    screen_index: int,
    nodes: Iterable[TextNode],
) -> Path:
    directory = screen_dir(session, screen_index)
    directory.mkdir(parents=True, exist_ok=True)
    csv_path = directory / "ui_text_nodes.csv"
    rows = _records_from_nodes(nodes)

    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SCREEN_TEXT_NODE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    return csv_path


def _read_csv_rows(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    if not path.exists():
        return [], []

    raw_bytes = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = raw_bytes.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise UnicodeDecodeError("csv", raw_bytes, 0, len(raw_bytes), "unable to decode CSV")

    reader = csv.DictReader(io.StringIO(text))
    fieldnames = list(reader.fieldnames or [])
    rows: list[dict[str, str]] = []
    for row in reader:
        rows.append({key: str(value) if value is not None else "" for key, value in row.items()})
    return fieldnames, rows


def _normalize_output_row(row: dict[str, object]) -> dict[str, str]:
    normalized: dict[str, str] = {}
    for column in OUTPUT_COLUMNS:
        value = row.get(column, "")
        normalized[column] = "" if value is None else str(value)
    return normalized


def _dedup_rows(rows: Iterable[dict[str, str]]) -> list[dict[str, str]]:
    seen: set[tuple[str, ...]] = set()
    deduped: list[dict[str, str]] = []
    for row in rows:
        key = tuple(str(row.get(column, "")) for column in DEDUP_COLUMNS)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped


def _write_rows(path: Path, rows: list[dict[str, str]]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=OUTPUT_COLUMNS)
        writer.writeheader()
        writer.writerows([{column: row.get(column, "") for column in OUTPUT_COLUMNS} for row in rows])
    return path


def write_session_rows(session: ListingCaptureSession, rows: Iterable[dict[str, object]]) -> Path:
    _, existing_rows = _read_csv_rows(session.session_csv_path)
    combined_rows = existing_rows + [_normalize_output_row(row) for row in rows]
    deduped_rows = _dedup_rows(combined_rows)
    return _write_rows(session.session_csv_path, deduped_rows)


def write_brand_raw_csv(session: ListingCaptureSession, rows: Iterable[dict[str, object]]) -> Path:
    _, existing_rows = _read_csv_rows(session.brand_raw_csv_path)
    combined_rows = existing_rows + [_normalize_output_row(row) for row in rows]
    deduped_rows = _dedup_rows(combined_rows)
    return _write_rows(session.brand_raw_csv_path, deduped_rows)
