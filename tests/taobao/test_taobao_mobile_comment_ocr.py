from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path


def load_core_module():
    return importlib.import_module("scripts.taobao.06_extract_taobao_mobile_comment_ocr_core")


def test_ocr_result_to_blocks_filters_confidence_and_normalizes_geometry():
    core = load_core_module()

    blocks = core.ocr_result_to_blocks(
        source_session_id="20260423_taobao_search_filtered_recapture",
        sample_group="01",
        page_type="comment",
        capture_index="01",
        screenshot_path="screenshots/01_comment_01.jpg",
        ocr_result=[
            [[[20.1, 120.2], [180.7, 120.0], [180.5, 156.1], [20.0, 156.0]], "  超赞  ", 0.99],
            [[[1, 1], [10, 1], [10, 10], [1, 10]], "低置信", 0.10],
        ],
        min_confidence=0.5,
    )

    assert len(blocks) == 1
    assert blocks[0].source_session_id == "20260423_taobao_search_filtered_recapture"
    assert blocks[0].sample_group == "01"
    assert blocks[0].page_type == "comment"
    assert blocks[0].capture_index == "01"
    assert blocks[0].block_index == 1
    assert blocks[0].text == "超赞"
    assert blocks[0].bounds == "[20,120][181,156]"
    assert blocks[0].center_x == 100.5
    assert blocks[0].center_y == 138.0


def test_read_comment_manifest_records_keeps_only_comment_rows(tmp_path: Path):
    core = load_core_module()
    manifest = tmp_path / "screenshot_manifest.csv"
    with manifest.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "sample_group",
                "page_type",
                "capture_index",
                "file_name",
                "relative_path",
                "brand_slug",
                "brand_name",
                "platform",
                "capture_method",
                "source_batch",
                "notes",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "sample_group": "01",
                "page_type": "detail",
                "capture_index": "01",
                "file_name": "01_detail_01.jpg",
                "relative_path": "screenshots/01_detail_01.jpg",
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "platform": "taobao",
                "capture_method": "manual_screenshot",
                "source_batch": "20260423_taobao_search_filtered_recapture",
                "notes": "",
            }
        )
        writer.writerow(
            {
                "sample_group": "01",
                "page_type": "comment",
                "capture_index": "01",
                "file_name": "01_comment_01.jpg",
                "relative_path": "screenshots/01_comment_01.jpg",
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "platform": "taobao",
                "capture_method": "manual_screenshot",
                "source_batch": "20260423_taobao_search_filtered_recapture",
                "notes": "",
            }
        )

    records = core.read_comment_manifest_records(manifest)

    assert len(records) == 1
    assert records[0].page_type == "comment"
    assert records[0].file_name == "01_comment_01.jpg"


def test_read_detail_lookup_maps_title_and_shop_by_session_and_sample_group(tmp_path: Path):
    core = load_core_module()
    detail_csv = tmp_path / "taobao_detail_top_raw_ocr.csv"
    with detail_csv.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "source_session_id",
                "sample_group",
                "screenshot_file",
                "raw_title",
                "raw_shop_name",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "source_session_id": "20260423_taobao_search_filtered_recapture",
                "sample_group": "01",
                "screenshot_file": "01_detail_01.jpg",
                "raw_title": "山东章丘大葱新鲜特级现挖",
                "raw_shop_name": "绿参食品专营店",
            }
        )

    detail_lookup = core.read_detail_lookup(detail_csv)

    assert detail_lookup[("20260423_taobao_search_filtered_recapture", "01")] == {
        "detail_screenshot_file": "01_detail_01.jpg",
        "detail_title_text": "山东章丘大葱新鲜特级现挖",
        "detail_shop_name": "绿参食品专营店",
    }


def test_extract_comment_rows_parses_visible_comment_fields_and_detail_backfill():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 1, "超赞", 0.99, 24, 120, 90, 152, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 2, "青禾***", 0.98, 24, 170, 138, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 3, "88VIP", 0.97, 150, 170, 214, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 4, "L4", 0.97, 224, 170, 260, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 5, "葱很新鲜, 甜脆, 分量足。", 0.98, 24, 230, 548, 312, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 6, "2026-04-23 规格:5斤装", 0.97, 24, 332, 320, 366, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 7, "买了2件", 0.97, 338, 332, 416, 366, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 8, "回购第2次", 0.96, 430, 332, 520, 366, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 9, "有图片", 0.96, 24, 388, 90, 420, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 10, "点赞 12", 0.96, 420, 388, 500, 420, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 11, "商家回复: 感谢支持", 0.96, 24, 442, 280, 510, "screenshots/01_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="comment",
        capture_index="01",
        file_name="01_comment_01.jpg",
        relative_path="screenshots/01_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    detail_lookup = {
        ("20260423_taobao_search_filtered_recapture", "01"): {
            "detail_screenshot_file": "01_detail_01.jpg",
            "detail_title_text": "山东章丘大葱新鲜特级现挖",
            "detail_shop_name": "绿参食品专营店",
        }
    }

    result = core.extract_comment_rows(record, blocks, detail_lookup=detail_lookup, ocr_path="screens/01/ocr.txt")

    assert len(result.comment_rows) == 1
    row = result.comment_rows[0]
    assert row["detail_screenshot_file"] == "01_detail_01.jpg"
    assert row["detail_title_text"] == "山东章丘大葱新鲜特级现挖"
    assert row["detail_shop_name"] == "绿参食品专营店"
    assert row["raw_rating_text"] == "超赞"
    assert row["raw_user_text"] == "青禾***"
    assert row["raw_user_vip_text"] == "88VIP"
    assert row["raw_user_level_text"] == "L4"
    assert row["raw_comment_text"] == "葱很新鲜, 甜脆, 分量足。"
    assert row["raw_comment_time_text"] == "2026-04-23"
    assert row["raw_sku_text"] == "规格:5斤装"
    assert row["raw_purchase_quantity_text"] == "买了2件"
    assert row["raw_repurchase_text"] == "回购第2次"
    assert row["raw_image_marker_text"] == "有图片"
    assert row["raw_like_count_text"] == "点赞 12"
    assert row["raw_seller_reply_text"] == "商家回复: 感谢支持"
    assert row["has_88vip"] == "1"
    assert row["has_image"] == "1"
    assert row["has_seller_reply"] == "1"
    assert row["is_repurchase"] == "1"
    assert row["like_count_value"] == "12"
    assert row["parse_confidence"] == "high"
    assert row["is_truncated"] == "0"
    assert row["truncation_position"] == "none"
    assert row["layout_warning"] == ""
    assert row["notes"] == ""
    assert result.exclusion_rows == []


def test_extract_comment_rows_excludes_default_positive_and_navigation_noise():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "02", "comment", "01", 1, "全部评价", 0.99, 18, 80, 120, 112, "screenshots/02_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "02", "comment", "01", 2, "有图", 0.99, 132, 80, 180, 112, "screenshots/02_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "02", "comment", "01", 3, "此用户没有填写评价", 0.99, 24, 210, 280, 244, "screenshots/02_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="02",
        page_type="comment",
        capture_index="01",
        file_name="02_comment_01.jpg",
        relative_path="screenshots/02_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/02/ocr.txt")

    assert result.comment_rows == []
    assert [row["exclude_reason"] for row in result.exclusion_rows] == [
        "navigation_or_filter_text",
        "navigation_or_filter_text",
        "default_positive_review",
    ]


def test_extract_comment_rows_marks_bottom_truncated_comment_as_low_confidence():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "03", "comment", "01", 1, "普通用户", 0.98, 24, 1680, 128, 1712, "screenshots/03_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "03", "comment", "01", 2, "葱很嫩, 但是最后一行没截全", 0.98, 24, 1740, 420, 1810, "screenshots/03_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="03",
        page_type="comment",
        capture_index="01",
        file_name="03_comment_01.jpg",
        relative_path="screenshots/03_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/03/ocr.txt")

    assert len(result.comment_rows) == 1
    row = result.comment_rows[0]
    assert row["raw_comment_text"] == "葱很嫩, 但是最后一行没截全"
    assert row["parse_confidence"] == "low"
    assert row["is_truncated"] == "1"
    assert row["truncation_position"] == "bottom"
    assert row["layout_warning"] == "bottom_cutoff"


def test_extract_comment_rows_keeps_followup_and_followup_time():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 1, "回头客***", 0.98, 24, 180, 140, 214, "screenshots/04_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 2, "第一次买就很满意。", 0.98, 24, 236, 360, 302, "screenshots/04_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 3, "2026-04-20 规格:3斤装", 0.98, 24, 320, 260, 354, "screenshots/04_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "04", "comment", "01", 4, "追评 2026-04-24 又买了一次, 还是很脆", 0.98, 24, 420, 520, 490, "screenshots/04_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="04",
        page_type="comment",
        capture_index="01",
        file_name="04_comment_01.jpg",
        relative_path="screenshots/04_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/04/ocr.txt")

    row = result.comment_rows[0]
    assert row["raw_followup_text"] == "追评 2026-04-24 又买了一次, 还是很脆"
    assert row["raw_followup_time_text"] == "2026-04-24"
    assert row["has_followup"] == "1"


def test_extract_comment_rows_excludes_generic_short_comment_and_marks_large_gap():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 1, "买家***", 0.98, 24, 180, 140, 214, "screenshots/05_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 2, "不错", 0.98, 24, 238, 88, 270, "screenshots/05_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 3, "普通用户", 0.98, 24, 740, 128, 774, "screenshots/05_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "05", "comment", "01", 4, "葱挺嫩, 物流也快。", 0.98, 24, 805, 320, 872, "screenshots/05_comment_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="05",
        page_type="comment",
        capture_index="01",
        file_name="05_comment_01.jpg",
        relative_path="screenshots/05_comment_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    result = core.extract_comment_rows(record, blocks, detail_lookup={}, ocr_path="screens/05/ocr.txt")

    assert len(result.comment_rows) == 1
    assert result.comment_rows[0]["layout_warning"] == "large_vertical_gap"
    assert result.exclusion_rows[0]["exclude_reason"] == "too_short_generic"


def test_write_outputs_creates_blocks_comment_rows_exclusions_ocr_text_and_metadata(tmp_path: Path):
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 1, "超赞", 0.99, 24, 120, 90, 152, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 2, "青禾***", 0.98, 24, 170, 138, 205, "screenshots/01_comment_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "comment", "01", 3, "葱很新鲜, 甜脆, 分量足。", 0.98, 24, 230, 548, 312, "screenshots/01_comment_01.jpg"),
    ]
    comment_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "comment_screenshot_file": "01_comment_01.jpg",
            "detail_screenshot_file": "01_detail_01.jpg",
            "screenshot_path": "screenshots/01_comment_01.jpg",
            "ocr_path": "screens/01/ocr.txt",
            "comment_id": "zhangqiu_dacong_taobao_comment_01_0001",
            "comment_index": "1",
            "detail_title_text": "山东章丘大葱新鲜特级现挖",
            "detail_shop_name": "绿参食品专营店",
            "raw_rating_text": "超赞",
            "raw_comment_text": "葱很新鲜, 甜脆, 分量足。",
            "raw_user_text": "青禾***",
            "raw_user_vip_text": "",
            "raw_user_level_text": "",
            "raw_purchase_quantity_text": "",
            "raw_comment_time_text": "",
            "raw_sku_text": "",
            "raw_repurchase_text": "",
            "raw_comment_tag_text": "",
            "raw_image_marker_text": "",
            "raw_followup_text": "",
            "raw_followup_time_text": "",
            "raw_like_count_text": "",
            "raw_seller_reply_text": "",
            "raw_extra_metadata_text": "",
            "comment_source_text": "超赞 | 青禾*** | 葱很新鲜, 甜脆, 分量足。",
            "has_88vip": "0",
            "has_image": "0",
            "has_followup": "0",
            "has_seller_reply": "0",
            "is_repurchase": "0",
            "like_count_value": "",
            "parse_confidence": "medium",
            "is_truncated": "0",
            "truncation_position": "none",
            "layout_warning": "",
            "parser_version": "taobao_comment_ocr_v1",
            "notes": "missing_comment_metadata",
        }
    ]
    exclusion_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "comment_screenshot_file": "01_comment_01.jpg",
            "screenshot_path": "screenshots/01_comment_01.jpg",
            "candidate_index": "2",
            "excluded_text": "此用户没有填写评价",
            "exclude_reason": "default_positive_review",
            "source_text": "此用户没有填写评价",
            "parser_version": "taobao_comment_ocr_v1",
            "notes": "",
        }
    ]

    written = core.write_ocr_outputs(
        output_dir=tmp_path / "comments" / "20260423_taobao_search_filtered_recapture",
        ocr_blocks=blocks,
        comment_rows=comment_rows,
        exclusion_rows=exclusion_rows,
        metadata={
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "ocr_engine": "rapidocr_onnxruntime",
            "comment_image_count": 1,
            "comment_row_count": 1,
            "exclusion_row_count": 1,
        },
    )

    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    comment_csv_rows = list(csv.DictReader(written.comment_csv.open(encoding="utf-8-sig")))
    exclusion_csv_rows = list(csv.DictReader(written.exclusion_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))
    ocr_text = (written.comment_csv.parent / "screens" / "01" / "ocr.txt").read_text(encoding="utf-8")

    assert block_rows[0]["text"] == "超赞"
    assert comment_csv_rows[0]["detail_shop_name"] == "绿参食品专营店"
    assert comment_csv_rows[0]["raw_comment_text"] == "葱很新鲜, 甜脆, 分量足。"
    assert exclusion_csv_rows[0]["exclude_reason"] == "default_positive_review"
    assert metadata["comment_row_count"] == 1
    assert "青禾***" in ocr_text


def test_reindex_comment_rows_across_group_pages_assigns_unique_ids():
    core = load_core_module()

    rows = core.reindex_comment_rows(
        [
            {
                "brand_slug": "laiwu_heizhu",
                "platform": "taobao",
                "sample_group": "01",
                "comment_screenshot_file": "01_comment_01.jpg",
                "comment_index": "1",
                "comment_id": "",
            },
            {
                "brand_slug": "laiwu_heizhu",
                "platform": "taobao",
                "sample_group": "01",
                "comment_screenshot_file": "01_comment_02.jpg",
                "comment_index": "1",
                "comment_id": "",
            },
        ]
    )

    assert [row["comment_index"] for row in rows] == ["1", "2"]
    assert [row["comment_id"] for row in rows] == [
        "laiwu_heizhu_taobao_comment_01_0001",
        "laiwu_heizhu_taobao_comment_01_0002",
    ]
