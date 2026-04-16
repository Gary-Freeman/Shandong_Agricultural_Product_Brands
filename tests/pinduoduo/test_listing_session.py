from __future__ import annotations

import csv
import json
from pathlib import Path

from scripts.pinduoduo._xml_parser import TextNode


def test_create_session_builds_directories_and_metadata(tmp_path):
    from scripts.pinduoduo._listing_session import create_session

    session = create_session(
        repo_root=tmp_path,
        brand_slug="shandong",
        search_keyword="大葱",
        device="Pixel 7",
        adb_path="/usr/bin/adb",
        now_text="20260416_142000",
        ocr_enabled=False,
        charles_session_path="",
        network_capture_notes="use wifi capture",
    )

    expected_session_id = "20260416_142000_shandong"
    assert session.session_id == expected_session_id
    assert session.root == tmp_path / "data/brands/shandong/pipelines/pinduoduo/listings/01_raw/sessions" / expected_session_id
    assert session.screens_root == session.root / "screens"
    assert session.session_csv_path == session.root / "pinduoduo_listings_raw_session.csv"
    assert session.brand_raw_csv_path == tmp_path / "data/brands/shandong/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv"

    metadata_path = session.root / "metadata.json"
    assert metadata_path.exists()
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert metadata == {
        "brand_slug": "shandong",
        "platform": "pinduoduo",
        "search_keyword": "大葱",
        "session_id": expected_session_id,
        "device": "Pixel 7",
        "adb_path": "/usr/bin/adb",
        "ocr_enabled": False,
        "charles_session_path": "",
        "network_capture_notes": "use wifi capture",
    }


def test_create_session_avoids_same_second_collisions(tmp_path):
    from scripts.pinduoduo._listing_session import create_session

    first = create_session(
        repo_root=tmp_path,
        brand_slug="zhangqiu_dacong",
        search_keyword="大葱",
        device="Pixel 7",
        adb_path="/usr/bin/adb",
        now_text="20260416_142000",
    )
    second = create_session(
        repo_root=tmp_path,
        brand_slug="zhangqiu_dacong",
        search_keyword="大葱",
        device="Pixel 7",
        adb_path="/usr/bin/adb",
        now_text="20260416_142000",
    )

    assert first.session_id == "20260416_142000_zhangqiu_dacong"
    assert second.session_id == "20260416_142000_zhangqiu_dacong_02"
    assert first.root != second.root
    assert first.root.exists()
    assert second.root.exists()
    assert (first.root / "metadata.json").exists()
    assert (second.root / "metadata.json").exists()


def test_write_screen_text_nodes_writes_csv(tmp_path):
    from scripts.pinduoduo._listing_session import create_session, write_screen_text_nodes

    session = create_session(
        repo_root=tmp_path,
        brand_slug="shandong",
        search_keyword="大葱",
        device="Pixel 7",
        adb_path="/usr/bin/adb",
        now_text="20260416_142000",
    )
    node = TextNode(
        text="商品A",
        class_name="android.widget.TextView",
        resource_id="com.xunmeng.pinduoduo:id/tv_title",
        bounds="[14,820][523,849]",
        left=14,
        top=820,
        right=523,
        bottom=849,
    )

    csv_path = write_screen_text_nodes(session, screen_index=1, nodes=[node])

    assert csv_path == session.screens_root / "0001" / "ui_text_nodes.csv"
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8-sig")))
    assert rows == [
        {
            "text": "商品A",
            "class_name": "android.widget.TextView",
            "resource_id": "com.xunmeng.pinduoduo:id/tv_title",
            "bounds": "[14,820][523,849]",
            "left": "14",
            "top": "820",
            "right": "523",
            "bottom": "849",
            "center_x": "268.5",
        }
    ]


def test_write_session_rows_writes_expected_columns_and_dedups(tmp_path):
    from scripts.pinduoduo._listing_session import OUTPUT_COLUMNS, create_session, write_session_rows

    session = create_session(
        repo_root=tmp_path,
        brand_slug="shandong",
        search_keyword="大葱",
        device="Pixel 7",
        adb_path="/usr/bin/adb",
        now_text="20260416_142000",
    )
    row = {column: "" for column in OUTPUT_COLUMNS}
    row.update(
        {
            "brand_slug": "shandong",
            "platform": "pinduoduo",
            "search_keyword": "大葱",
            "session_id": session.session_id,
            "screen_index": 1,
            "card_index": 1,
            "raw_title": "商品A",
            "raw_price_text": "¥ 7",
            "raw_heat_text": "10万人下单",
        }
    )

    csv_path = write_session_rows(session, [row, row])

    assert csv_path == session.session_csv_path
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.reader(handle)
        rows = list(reader)

    assert rows[0] == OUTPUT_COLUMNS
    assert rows[1] == [str(row.get(column, "")) for column in OUTPUT_COLUMNS]
    assert len(rows) == 2


def test_write_brand_raw_csv_dedups_repeated_rows(tmp_path):
    from scripts.pinduoduo._listing_session import OUTPUT_COLUMNS, create_session, write_brand_raw_csv

    session = create_session(
        repo_root=tmp_path,
        brand_slug="shandong",
        search_keyword="大葱",
        device="Pixel 7",
        adb_path="/usr/bin/adb",
        now_text="20260416_142000",
    )
    row = {column: "" for column in OUTPUT_COLUMNS}
    row.update(
        {
            "brand_slug": "shandong",
            "platform": "pinduoduo",
            "search_keyword": "大葱",
            "session_id": session.session_id,
            "screen_index": 1,
            "card_index": 1,
            "raw_title": "商品A",
            "raw_price_text": "¥ 7",
            "raw_heat_text": "10万人下单",
        }
    )

    csv_path = write_brand_raw_csv(session, [row, row])
    assert csv_path == session.brand_raw_csv_path

    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        rows = list(reader)

    assert rows == [{column: str(row.get(column, "")) for column in OUTPUT_COLUMNS}]
