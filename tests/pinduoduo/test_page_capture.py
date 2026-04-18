from __future__ import annotations

import csv
import json
from pathlib import Path

from scripts.pinduoduo._adb import AdbConfig, AdbError
from scripts.pinduoduo._xml_parser import TextNode


def test_create_page_capture_session_uses_stage_layout(tmp_path):
    from scripts.pinduoduo._page_capture import capture_dir, create_page_capture_session

    session = create_page_capture_session(
        repo_root=tmp_path,
        brand_slug="tengzhou_malingshu",
        stage_name="details",
        session_kind="detail",
        device="127.0.0.1:16384",
        adb_path="adb.exe",
        now_text="20260418_110000",
    )

    expected_session_id = "20260418_110000_tengzhou_malingshu_detail"
    assert session.session_id == expected_session_id
    assert session.root == (
        tmp_path
        / "data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw/sessions"
        / expected_session_id
    )
    assert session.captures_root == session.root / "captures"
    assert session.session_csv_path == session.root / "pinduoduo_detail_raw_session.csv"
    assert session.brand_raw_csv_path == (
        tmp_path / "data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw/pinduoduo_detail_raw.csv"
    )
    assert capture_dir(session, 1) == session.captures_root / "0001"
    assert capture_dir(session, 1).exists()

    metadata = json.loads((session.root / "metadata.json").read_text(encoding="utf-8"))
    assert metadata["brand_slug"] == "tengzhou_malingshu"
    assert metadata["platform"] == "pinduoduo"
    assert metadata["stage_name"] == "details"
    assert metadata["session_kind"] == "detail"
    assert metadata["device"] == "127.0.0.1:16384"
    assert metadata["adb_path"] == "adb.exe"


def test_write_text_nodes_csv(tmp_path):
    from scripts.pinduoduo._page_capture import write_text_nodes_csv

    node = TextNode(
        text="\u5546\u54c1\u8be6\u60c5",
        class_name="android.widget.TextView",
        resource_id="title",
        bounds="[10,20][210,60]",
        left=10,
        top=20,
        right=210,
        bottom=60,
    )

    csv_path = write_text_nodes_csv(tmp_path, [node])

    assert csv_path == tmp_path / "ui_text_nodes.csv"
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))
    assert rows == [
        {
            "text": "\u5546\u54c1\u8be6\u60c5",
            "class_name": "android.widget.TextView",
            "resource_id": "title",
            "bounds": "[10,20][210,60]",
            "left": "10",
            "top": "20",
            "right": "210",
            "bottom": "60",
            "center_x": "110.0",
        }
    ]


def test_capture_current_page_uses_adb_helpers_and_writes_artifacts(tmp_path, monkeypatch):
    from scripts.pinduoduo import _page_capture as page_capture

    session = page_capture.create_page_capture_session(
        repo_root=tmp_path,
        brand_slug="yicheng_shiliu",
        stage_name="details",
        session_kind="detail",
        device="127.0.0.1:16384",
        adb_path="adb.exe",
        now_text="20260418_120000",
    )

    def fake_screenshot(config: AdbConfig, output_path: Path) -> Path:
        output_path.write_bytes(b"png")
        return output_path

    def fake_xml(config: AdbConfig, output_path: Path) -> Path:
        output_path.write_text(
            """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node text="\u5c71\u4e1c\u5cc4\u57ce\u77f3\u69b4" resource-id="title" class="android.widget.TextView" bounds="[1,2][3,4]" /></hierarchy>
""",
            encoding="utf-8",
        )
        return output_path

    monkeypatch.setattr(page_capture, "capture_screenshot", fake_screenshot)
    monkeypatch.setattr(page_capture, "dump_window_xml", fake_xml)

    captured = page_capture.capture_current_page(
        AdbConfig(adb_path=Path("adb.exe"), device="127.0.0.1:16384"),
        session,
        capture_index=1,
    )

    assert captured.capture_index == 1
    assert captured.capture_directory == session.captures_root / "0001"
    assert captured.screenshot_path.read_bytes() == b"png"
    assert captured.xml_path.exists()
    assert captured.ui_text_nodes_path.exists()
    assert [node.text for node in captured.text_nodes] == ["\u5c71\u4e1c\u5cc4\u57ce\u77f3\u69b4"]


def test_capture_current_page_can_keep_screenshot_when_xml_dump_fails(tmp_path, monkeypatch):
    from scripts.pinduoduo import _page_capture as page_capture

    session = page_capture.create_page_capture_session(
        repo_root=tmp_path,
        brand_slug="tengzhou_malingshu",
        stage_name="details",
        session_kind="detail",
        device="127.0.0.1:16416",
        adb_path="adb.exe",
        now_text="20260418_150000",
    )

    def fake_screenshot(config: AdbConfig, output_path: Path) -> Path:
        output_path.write_bytes(b"png")
        return output_path

    def fake_xml(config: AdbConfig, output_path: Path) -> Path:
        raise AdbError("ERROR: could not get idle state.")

    monkeypatch.setattr(page_capture, "capture_screenshot", fake_screenshot)
    monkeypatch.setattr(page_capture, "dump_window_xml", fake_xml)

    captured = page_capture.capture_current_page(
        AdbConfig(adb_path=Path("adb.exe"), device="127.0.0.1:16416"),
        session,
        capture_index=1,
        allow_xml_failure=True,
    )

    assert captured.screenshot_path.read_bytes() == b"png"
    assert captured.xml_path == session.captures_root / "0001" / "window.xml"
    assert not captured.xml_path.exists()
    assert captured.xml_error_path == session.captures_root / "0001" / "xml_error.txt"
    assert "could not get idle state" in captured.xml_error_path.read_text(encoding="utf-8")
    assert captured.text_nodes == []
    assert list(csv.DictReader(captured.ui_text_nodes_path.open(encoding="utf-8-sig"))) == []
