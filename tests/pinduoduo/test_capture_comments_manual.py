from __future__ import annotations

import csv
import importlib

from scripts.pinduoduo._page_capture import create_page_capture_session


core = importlib.import_module("scripts.pinduoduo.06_capture_comments_manual_core")


def test_extract_visible_comment_rows_filters_navigation_noise():
    rows = core.extract_visible_comment_rows(
        [
            "\u9996\u9875",
            "\u5546\u54c1\u8bc4\u4ef7",
            "\u571f\u8c46\u5f88\u65b0\u9c9c\uff0c\u716e\u51fa\u6765\u5f88\u9762\uff0c\u53d1\u8d27\u5730\u662f\u67a3\u5e84",
            "\u89c4\u683c\uff1a5\u65a4\u88c5",
            "2026-04-17",
            "\u7269\u6d41\u5f88\u5feb\uff0c\u4e2a\u5934\u5747\u5300",
        ],
        target_id="tengzhou_malingshu_pdd_review_000001",
        brand_slug="tengzhou_malingshu",
        comment_session_id="session-1",
        capture_index=1,
        capture_time="2026-04-18T14:00:00+08:00",
        screenshot_path="screen.png",
        xml_path="window.xml",
        ui_text_nodes_path="ui_text_nodes.csv",
    )

    assert [row["comment_text"] for row in rows] == [
        "\u571f\u8c46\u5f88\u65b0\u9c9c\uff0c\u716e\u51fa\u6765\u5f88\u9762\uff0c\u53d1\u8d27\u5730\u662f\u67a3\u5e84",
        "\u7269\u6d41\u5f88\u5feb\uff0c\u4e2a\u5934\u5747\u5300",
    ]
    assert rows[0]["comment_sku_text"] == "\u89c4\u683c\uff1a5\u65a4\u88c5"
    assert rows[0]["comment_time_text"] == "2026-04-17"
    assert rows[0]["comment_index"] == "1"
    assert rows[1]["comment_index"] == "2"
    assert all(row["parser_version"] == core.PARSER_VERSION for row in rows)


def test_write_comment_rows_appends_session_and_brand_raw(tmp_path):
    session = create_page_capture_session(
        repo_root=tmp_path,
        brand_slug="tengzhou_malingshu",
        stage_name="comments",
        session_kind="comments",
        device="127.0.0.1:16384",
        adb_path="adb.exe",
        now_text="20260418_140000",
    )
    row = {column: "" for column in core.COMMENT_RAW_COLUMNS}
    row.update(
        {
            "target_id": "tengzhou_malingshu_pdd_review_000001",
            "brand_slug": "tengzhou_malingshu",
            "platform": "pinduoduo",
            "comment_session_id": session.session_id,
            "capture_index": "1",
            "comment_index": "1",
            "comment_text": "\u53d1\u8d27\u5f88\u5feb\uff0c\u571f\u8c46\u65b0\u9c9c",
            "parser_version": core.PARSER_VERSION,
        }
    )

    session_path, brand_path = core.write_comment_rows(session.session_csv_path, session.brand_raw_csv_path, [row])

    assert session_path == session.session_csv_path
    assert brand_path == session.brand_raw_csv_path
    with session_path.open(encoding="utf-8-sig", newline="") as handle:
        session_rows = list(csv.DictReader(handle))
    with brand_path.open(encoding="utf-8-sig", newline="") as handle:
        brand_rows = list(csv.DictReader(handle))

    assert session_rows == brand_rows
    assert session_rows[0]["comment_text"] == "\u53d1\u8d27\u5f88\u5feb\uff0c\u571f\u8c46\u65b0\u9c9c"
    assert list(session_rows[0].keys()) == core.COMMENT_RAW_COLUMNS
