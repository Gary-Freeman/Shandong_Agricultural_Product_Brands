from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Iterable
from zoneinfo import ZoneInfo

from scripts.pinduoduo._adb import AdbConfig, AdbError, capture_screenshot, dump_window_xml
from scripts.pinduoduo._listing_session import SCREEN_TEXT_NODE_COLUMNS
from scripts.pinduoduo._xml_parser import TextNode, extract_text_nodes, text_nodes_to_records


@dataclass(frozen=True, slots=True)
class PageCaptureSession:
    repo_root: Path
    brand_slug: str
    stage_name: str
    session_kind: str
    session_id: str
    root: Path
    captures_root: Path
    session_csv_path: Path
    brand_raw_csv_path: Path


@dataclass(frozen=True, slots=True)
class CapturedPage:
    capture_index: int
    capture_directory: Path
    screenshot_path: Path
    xml_path: Path
    ui_text_nodes_path: Path
    text_nodes: list[TextNode]
    xml_error_path: Path | None = None
    xml_error: str = ""


def current_session_stamp() -> str:
    try:
        tz = ZoneInfo("Asia/Shanghai")
    except Exception:
        tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).strftime("%Y%m%d_%H%M%S")


def _stage_raw_root(repo_root: Path, brand_slug: str, stage_name: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / stage_name
        / "01_raw"
    )


def _allocate_session_root(
    *,
    repo_root: Path,
    brand_slug: str,
    stage_name: str,
    session_kind: str,
    stamp_text: str,
) -> tuple[str, Path]:
    raw_root = _stage_raw_root(repo_root, brand_slug, stage_name)
    for attempt in range(1, 1000):
        suffix = "" if attempt == 1 else f"_{attempt:02d}"
        session_id = f"{stamp_text}_{brand_slug}_{session_kind}{suffix}"
        root = raw_root / "sessions" / session_id
        if root.exists():
            continue
        try:
            root.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            continue
        return session_id, root
    raise RuntimeError("Unable to allocate a unique pinduoduo page capture session directory")


def create_page_capture_session(
    *,
    repo_root: Path,
    brand_slug: str,
    stage_name: str,
    session_kind: str,
    device: str,
    adb_path: str,
    now_text: str | None = None,
) -> PageCaptureSession:
    repo_root = Path(repo_root)
    session_id, root = _allocate_session_root(
        repo_root=repo_root,
        brand_slug=brand_slug,
        stage_name=stage_name,
        session_kind=session_kind,
        stamp_text=now_text or current_session_stamp(),
    )
    raw_root = _stage_raw_root(repo_root, brand_slug, stage_name)
    captures_root = root / "captures"
    session_csv_path = root / f"pinduoduo_{session_kind}_raw_session.csv"
    brand_raw_csv_path = raw_root / f"pinduoduo_{session_kind}_raw.csv"
    captures_root.mkdir(parents=True, exist_ok=True)

    metadata = {
        "brand_slug": brand_slug,
        "platform": "pinduoduo",
        "stage_name": stage_name,
        "session_kind": session_kind,
        "session_id": session_id,
        "device": device,
        "adb_path": adb_path,
    }
    (root / "metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    return PageCaptureSession(
        repo_root=repo_root,
        brand_slug=brand_slug,
        stage_name=stage_name,
        session_kind=session_kind,
        session_id=session_id,
        root=root,
        captures_root=captures_root,
        session_csv_path=session_csv_path,
        brand_raw_csv_path=brand_raw_csv_path,
    )


def capture_dir(session: PageCaptureSession, capture_index: int) -> Path:
    directory = session.captures_root / f"{int(capture_index):04d}"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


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


def write_text_nodes_csv(capture_directory: Path, nodes: Iterable[TextNode]) -> Path:
    capture_directory = Path(capture_directory)
    capture_directory.mkdir(parents=True, exist_ok=True)
    csv_path = capture_directory / "ui_text_nodes.csv"
    rows = _records_from_nodes(nodes)

    with csv_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SCREEN_TEXT_NODE_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return csv_path


def capture_current_page(
    config: AdbConfig,
    session: PageCaptureSession,
    *,
    capture_index: int,
    allow_xml_failure: bool = False,
) -> CapturedPage:
    directory = capture_dir(session, capture_index)
    screenshot_path = capture_screenshot(config, directory / "screen.png")
    xml_path = directory / "window.xml"
    xml_error_path: Path | None = None
    xml_error = ""
    try:
        xml_path = dump_window_xml(config, xml_path)
        xml_text = xml_path.read_text(encoding="utf-8", errors="replace")
        text_nodes = extract_text_nodes(xml_text)
    except AdbError as exc:
        if not allow_xml_failure:
            raise
        xml_error = str(exc)
        xml_error_path = directory / "xml_error.txt"
        xml_error_path.write_text(xml_error, encoding="utf-8")
        text_nodes = []
    ui_text_nodes_path = write_text_nodes_csv(directory, text_nodes)
    return CapturedPage(
        capture_index=int(capture_index),
        capture_directory=directory,
        screenshot_path=screenshot_path,
        xml_path=xml_path,
        ui_text_nodes_path=ui_text_nodes_path,
        text_nodes=text_nodes,
        xml_error_path=xml_error_path,
        xml_error=xml_error,
    )
