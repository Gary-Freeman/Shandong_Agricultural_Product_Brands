from __future__ import annotations

import csv
import importlib

from scripts.pinduoduo._page_capture import create_page_capture_session


core = importlib.import_module("scripts.pinduoduo.05_capture_detail_manual_core")


def test_extract_detail_fields_keeps_candidate_fields():
    fields = core.extract_detail_fields(
        [
            "\u5c71\u4e1c\u6ed5\u5dde\u9ec4\u76ae\u571f\u8c46\u65b0\u9c9c\u73b0\u6316",
            "\u5238\u540e \u00a512.8",
            "\u5df2\u62fc10\u4e07+\u4ef6",
            "\u6ed5\u5dde\u519c\u4ea7\u54c1\u65d7\u8230\u5e97",
            "\u4ea7\u5730 \u5c71\u4e1c\u7701\u67a3\u5e84\u5e02\u6ed5\u5dde\u5e02",
            "\u9000\u8d27\u5305\u8fd0\u8d39 \u574f\u4e86\u5305\u8d54",
            "\u89c4\u683c 5\u65a4\u88c5",
            "\u5546\u54c1\u8bc4\u4ef7 2\u4e07+",
        ]
    )

    assert fields["detail_title"] == "\u5c71\u4e1c\u6ed5\u5dde\u9ec4\u76ae\u571f\u8c46\u65b0\u9c9c\u73b0\u6316"
    assert fields["detail_price_text"] == "\u5238\u540e \u00a512.8"
    assert fields["detail_sales_text"] == "\u5df2\u62fc10\u4e07+\u4ef6"
    assert fields["detail_seller_text"] == "\u6ed5\u5dde\u519c\u4ea7\u54c1\u65d7\u8230\u5e97"
    assert fields["detail_origin_text"] == "\u4ea7\u5730 \u5c71\u4e1c\u7701\u67a3\u5e84\u5e02\u6ed5\u5dde\u5e02"
    assert fields["detail_service_text"] == "\u9000\u8d27\u5305\u8fd0\u8d39 \u574f\u4e86\u5305\u8d54"
    assert fields["detail_spec_text"] == "\u89c4\u683c 5\u65a4\u88c5"
    assert fields["detail_comment_summary_text"] == "\u5546\u54c1\u8bc4\u4ef7 2\u4e07+"
    assert fields["source_text_node_count"] == "8"
    assert "\u6ed5\u5dde\u519c\u4ea7\u54c1\u65d7\u8230\u5e97" in fields["detail_all_text"]


def test_extract_detail_fields_uses_geo_fallback_when_origin_label_missing():
    fields = core.extract_detail_fields(
        [
            "\u6b63\u5b97\u5cc4\u57ce\u77f3\u69b4\u9c9c\u679c",
            "\u5c71\u4e1c\u67a3\u5e84\u76f4\u53d1",
            "\u00a529.9",
        ]
    )

    assert fields["detail_title"] == "\u6b63\u5b97\u5cc4\u57ce\u77f3\u69b4\u9c9c\u679c"
    assert fields["detail_origin_text"] == "\u5c71\u4e1c\u67a3\u5e84\u76f4\u53d1"


def test_extract_detail_fields_filters_promo_and_joins_wrapped_product_title():
    fields = core.extract_detail_fields(
        [
            "1/6",
            "\u5927\u4fc3\u4ef7",
            "\u00a5",
            "9.5",
            "\u5927\u4fc3\u76f4\u964d14.5\u5143",
            "8\u4eba\u60f3\u62fc",
            "\u751f\u9c9c\u5b89\u5fc3\u8d2d",
            "\u574f\u4e86\u5305\u8d54",
            "\u7f3a\u91cd\u5305\u9000",
            "\u5c71\u4e1c\u6ed5\u5dde\u6b63\u5b97\u65b0\u9c9c\u571f\u8c46\u9a6c\u94c3\u85af\u5927\u571f\u8c46\u8ff7\u4f60\u9ec4\u76ae\u9ec4\u5fc3\u519c",
            "\u5bb6\u81ea\u79cd\u7c89\u7cef\u53ef\u53e3",
            "\u679c\u5c1a\u658b\u65d7\u8230\u5e97",
            "48\u5c0f\u65f6\u53d1\u8d27",
        ]
    )

    assert fields["detail_title"] == (
        "\u5c71\u4e1c\u6ed5\u5dde\u6b63\u5b97\u65b0\u9c9c\u571f\u8c46\u9a6c\u94c3\u85af\u5927\u571f\u8c46\u8ff7\u4f60\u9ec4\u76ae\u9ec4\u5fc3\u519c"
        "\u5bb6\u81ea\u79cd\u7c89\u7cef\u53ef\u53e3"
    )
    assert fields["detail_price_text"] == "\u00a5 9.5"
    assert fields["detail_sales_text"] == "8\u4eba\u60f3\u62fc"
    assert fields["detail_seller_text"] == "\u679c\u5c1a\u658b\u65d7\u8230\u5e97"
    assert fields["detail_origin_text"] == "48\u5c0f\u65f6\u53d1\u8d27"


def test_write_detail_rows_appends_session_and_brand_raw(tmp_path):
    session = create_page_capture_session(
        repo_root=tmp_path,
        brand_slug="tengzhou_malingshu",
        stage_name="details",
        session_kind="detail",
        device="127.0.0.1:16384",
        adb_path="adb.exe",
        now_text="20260418_130000",
    )
    row = {column: "" for column in core.DETAIL_RAW_COLUMNS}
    row.update(
        {
            "target_id": "tengzhou_malingshu_pdd_review_000001",
            "brand_slug": "tengzhou_malingshu",
            "platform": "pinduoduo",
            "detail_session_id": session.session_id,
            "capture_index": "1",
            "detail_title": "\u5c71\u4e1c\u6ed5\u5dde\u571f\u8c46",
            "parser_version": core.PARSER_VERSION,
        }
    )

    session_path, brand_path = core.write_detail_rows(session, [row])

    assert session_path == session.session_csv_path
    assert brand_path == session.brand_raw_csv_path
    with session_path.open(encoding="utf-8-sig", newline="") as handle:
        session_rows = list(csv.DictReader(handle))
    with brand_path.open(encoding="utf-8-sig", newline="") as handle:
        brand_rows = list(csv.DictReader(handle))

    assert session_rows == brand_rows
    assert session_rows[0]["detail_title"] == "\u5c71\u4e1c\u6ed5\u5dde\u571f\u8c46"
    assert list(session_rows[0].keys()) == core.DETAIL_RAW_COLUMNS
