from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path


def load_core_module():
    return importlib.import_module("scripts.taobao.05_extract_taobao_mobile_detail_ocr_core")


def test_ocr_result_to_blocks_filters_confidence_and_normalizes_geometry():
    core = load_core_module()

    blocks = core.ocr_result_to_blocks(
        source_session_id="20260423_taobao_search_filtered_recapture",
        sample_group="01",
        page_type="detail",
        capture_index="01",
        screenshot_path="screenshots/01_detail_01.jpg",
        ocr_result=[
            [[[10.2, 20.8], [100.4, 20.1], [100.9, 50.5], [10.1, 50.2]], " 券后￥28.47 ", 0.98],
            [[[1, 1], [9, 1], [9, 9], [1, 9]], "低置信", 0.20],
        ],
        min_confidence=0.5,
    )

    assert len(blocks) == 1
    assert blocks[0].source_session_id == "20260423_taobao_search_filtered_recapture"
    assert blocks[0].sample_group == "01"
    assert blocks[0].page_type == "detail"
    assert blocks[0].capture_index == "01"
    assert blocks[0].block_index == 1
    assert blocks[0].text == "券后￥28.47"
    assert blocks[0].confidence == 0.98
    assert blocks[0].bounds == "[10,20][101,50]"
    assert blocks[0].center_x == 55.5
    assert blocks[0].center_y == 35.0
    assert blocks[0].source_detail_image == "screenshots/01_detail_01.jpg"
    assert blocks[0].band_id == 1
    assert blocks[0].band_name == "title_price"
    assert blocks[0].band_top == 0
    assert blocks[0].band_bottom == 980


def test_read_detail_manifest_records_keeps_only_detail_rows(tmp_path: Path):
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

    records = core.read_detail_manifest_records(manifest)

    assert len(records) == 1
    assert records[0].sample_group == "01"
    assert records[0].page_type == "detail"
    assert records[0].file_name == "01_detail_01.jpg"
    assert records[0].relative_path == "screenshots/01_detail_01.jpg"


def test_extract_detail_top_record_reads_fields_from_matching_bands_only():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "天猫", 0.99, 20, 875, 80, 910, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "券后￥28.47", 0.99, 20, 920, 220, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 3, "补贴优惠共减5.43", 0.98, 230, 920, 520, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 4, "已售 1万+", 0.98, 530, 920, 700, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 5, "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97, 20, 945, 710, 995, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 6, "7天无理由退换", 0.95, 20, 1000, 230, 1040, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 7, "山东济南", 0.96, 20, 1120, 150, 1160, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 8, "快递: 免运费", 0.96, 160, 1120, 330, 1160, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 9, "1斤 特级去皮...", 0.94, 20, 1430, 210, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 10, "2斤 特级去皮...", 0.94, 230, 1430, 420, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 11, "共5款", 0.94, 610, 1430, 710, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 12, "绿参食品专营店", 0.96, 20, 1760, 260, 1770, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 13, "36.8万粉丝", 0.96, 280, 1760, 430, 1770, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 14, "宝贝质量 4.6 中", 0.96, 20, 1770, 210, 1778, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 15, "物流速度 4.9 高", 0.96, 230, 1770, 420, 1778, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 16, "服务保障 4.8 高", 0.96, 440, 1770, 630, 1778, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 17, "山东济南", 0.96, 20, 1430, 150, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 18, "快递: 免运费", 0.96, 160, 1430, 330, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 19, "绿参食品专营店", 0.96, 20, 1120, 260, 1160, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 20, "服务保障 4.8 高", 0.96, 440, 1430, 630, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 17, "评价·6000+", 0.99, 20, 1780, 220, 1820, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 18, "产品参数", 0.99, 20, 5000, 220, 5050, "screenshots/01_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_price_text"] == "券后￥28.47"
    assert row["raw_shop_platform_badge"] == "天猫"
    assert row["raw_subsidy_text"] == "补贴优惠共减5.43"
    assert row["raw_sales_text"] == "已售 1万+"
    assert row["raw_title"] == "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头"
    assert row["raw_delivery_text"] == "山东济南 | 快递: 免运费"
    assert row["raw_sku_options_text"] == "1斤 特级去皮... | 2斤 特级去皮..."
    assert row["raw_sku_option_count_text"] == "共5款"
    assert row["raw_service_text"] == "7天无理由退换"
    assert row["raw_shop_name"] == "绿参食品专营店"
    assert row["raw_shop_fans_text"] == "36.8万粉丝"
    assert row["raw_shop_score_text"] == "宝贝质量 4.6 中 | 物流速度 4.9 高 | 服务保障 4.8 高"
    assert row["raw_shop_product_quality_text"] == "宝贝质量 4.6 中"
    assert row["raw_shop_logistics_speed_text"] == "物流速度 4.9 高"
    assert row["raw_shop_service_score_text"] == "服务保障 4.8 高"
    assert row["raw_shop_service_guarantee_text"] == "服务保障 4.8 高"
    assert "评价·6000+" not in row["top_source_text"]
    assert "产品参数" not in row["top_source_text"]
    assert row["notes"] == ""


def test_extract_detail_top_fields_stops_before_review_and_detail_content():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "天猫", 0.99, 20, 875, 80, 910, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "券后￥28.47", 0.99, 20, 920, 220, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 3, "补贴优惠共减5.43", 0.98, 230, 920, 520, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 4, "已售 1万+", 0.98, 530, 920, 700, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 5, "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97, 20, 945, 710, 995, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 6, "山东济南", 0.96, 20, 1120, 150, 1160, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 7, "快递: 免运费", 0.96, 160, 1120, 330, 1160, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 8, "7天无理由退换", 0.95, 20, 1000, 230, 1040, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 9, "1斤 特级去皮...", 0.94, 20, 1430, 210, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 10, "2斤 特级去皮...", 0.94, 230, 1430, 420, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 11, "共5款", 0.94, 610, 1430, 710, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 12, "绿参食品专营店", 0.96, 20, 1760, 260, 1770, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 13, "36.8万粉丝", 0.96, 280, 1760, 430, 1770, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 14, "宝贝质量 4.6 中", 0.96, 20, 1770, 210, 1778, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 15, "物流速度 4.9 高", 0.96, 230, 1770, 420, 1778, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 16, "服务保障 4.8 高", 0.96, 440, 1770, 630, 1778, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 17, "评价·6000+", 0.99, 20, 1780, 220, 1820, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 18, "产品参数", 0.99, 20, 5000, 220, 5050, "screenshots/01_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_price_text"] == "券后￥28.47"
    assert row["raw_shop_platform_badge"] == "天猫"
    assert row["raw_subsidy_text"] == "补贴优惠共减5.43"
    assert row["raw_sales_text"] == "已售 1万+"
    assert row["raw_title"] == "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头"
    assert row["raw_delivery_text"] == "山东济南 | 快递: 免运费"
    assert row["raw_sku_options_text"] == "1斤 特级去皮... | 2斤 特级去皮..."
    assert row["raw_sku_option_count_text"] == "共5款"
    assert row["raw_service_text"] == "7天无理由退换"
    assert row["raw_shop_name"] == "绿参食品专营店"
    assert row["raw_shop_fans_text"] == "36.8万粉丝"
    assert row["raw_shop_score_text"] == "宝贝质量 4.6 中 | 物流速度 4.9 高 | 服务保障 4.8 高"
    assert row["raw_shop_product_quality_text"] == "宝贝质量 4.6 中"
    assert row["raw_shop_logistics_speed_text"] == "物流速度 4.9 高"
    assert row["raw_shop_service_score_text"] == "服务保障 4.8 高"
    assert row["raw_shop_service_guarantee_text"] == "服务保障 4.8 高"
    assert "评价·6000+" not in row["top_source_text"]
    assert "产品参数" not in row["top_source_text"]
    assert row["notes"] == ""


def test_extract_detail_top_record_reassembles_fragmented_price_and_filters_title_noise():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "z**0：好像没有那么正", 0.98, 40, 120, 320, 160, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "图集套装", 0.98, 40, 180, 180, 220, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 3, "28", 0.98, 60, 420, 100, 455, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 4, "补贴优惠共减?5.43", 0.98, 120, 420, 340, 455, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 5, "券后￥", 0.98, 60, 470, 160, 505, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 6, ".47", 0.98, 170, 470, 210, 505, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 7, "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大", 0.98, 40, 620, 600, 670, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 8, "葱特产蔬菜香红葱头", 0.98, 40, 690, 360, 740, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 9, "天猫", 0.98, 40, 760, 100, 800, "screenshots/01_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_price_text"] == "券后￥28.47"
    assert row["raw_title"] == "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头"


def test_extract_detail_top_record_prefers_real_shop_name_over_store_metrics():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "店铺一年回头客10万", 0.98, 40, 1760, 300, 1800, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "店铺评分超过99%同行", 0.98, 40, 1810, 300, 1850, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 3, "绿参食品专营店", 0.98, 40, 1860, 260, 1900, "screenshots/01_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_shop_name"] == "绿参食品专营店"


def test_extract_detail_top_record_does_not_treat_store_promos_or_hotel_text_as_shop_name():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "店铺新客减2元", 0.98, 40, 1760, 260, 1800, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "新鲜蔬菜新鲜脆萝酒店专用", 0.98, 40, 1810, 320, 1850, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 3, "店铺评分超过99%同行", 0.98, 40, 1860, 300, 1900, "screenshots/01_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_shop_name"] == ""
    assert row["raw_shop_score_text"] == "店铺评分超过99%同行"


def test_extract_detail_top_record_extracts_shop_name_prefix_from_embedded_store_text():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "正宗山东章丘铁杆大葱旗舰店新鲜即生吃甜", 0.98, 40, 1430, 520, 1470, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "天猫", 0.98, 540, 1430, 620, 1470, "screenshots/01_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_shop_name"] == "正宗山东章丘铁杆大葱旗舰店"


def test_extract_detail_top_record_uses_shop_structure_below_review_and_qanda():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "评价·6000+", 0.98, 60, 2684, 260, 2720, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "问大家·61", 0.98, 60, 3939, 240, 3975, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 3, "做饺子好吃吗？6个回答", 0.98, 120, 4065, 400, 4105, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 4, "绿参食品专营店", 0.98, 296, 4542, 540, 4582, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 5, "天猫★★★★★4.836.6万粉丝", 0.98, 293, 4608, 760, 4648, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 6, "宝贝质量4.6中", 0.98, 76, 4817, 290, 4850, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 7, "物流速度4.9高", 0.98, 479, 4817, 690, 4850, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 8, "服务保障4.8", 0.98, 877, 4809, 1060, 4845, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 9, "进店逛逛", 0.98, 207, 5040, 360, 5075, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 10, "全部宝贝", 0.98, 843, 5043, 980, 5078, "screenshots/01_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="01",
        page_type="detail",
        capture_index="01",
        file_name="01_detail_01.jpg",
        relative_path="screenshots/01_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/01/ocr.txt")

    assert row["raw_shop_name"] == "绿参食品专营店"
    assert row["raw_shop_fans_text"] == "36.6万粉丝"
    assert row["raw_shop_score_text"] == "宝贝质量4.6中 | 物流速度4.9高 | 服务保障4.8"


def test_extract_detail_top_record_normalizes_merged_shop_fans_and_invalid_scores():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "04", "detail", "01", 1, "果寨主旗舰店", 0.98, 295, 4694, 520, 4734, "screenshots/04_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "04", "detail", "01", 2, "天猫★★★★14.62868粉丝", 0.98, 290, 4758, 760, 4798, "screenshots/04_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "04", "detail", "01", 3, "宝贝质量4.1低", 0.98, 73, 4969, 290, 5004, "screenshots/04_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "04", "detail", "01", 4, "物流速度4.8高", 0.98, 476, 4966, 690, 5001, "screenshots/04_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "04", "detail", "01", 5, "服务保障4.顶部", 0.98, 874, 4959, 1060, 4994, "screenshots/04_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "04", "detail", "01", 6, "进店逛逛", 0.98, 206, 5040, 360, 5075, "screenshots/04_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="04",
        page_type="detail",
        capture_index="01",
        file_name="04_detail_01.jpg",
        relative_path="screenshots/04_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/04/ocr.txt")

    assert row["raw_shop_name"] == "果寨主旗舰店"
    assert row["raw_shop_fans_text"] == "2868粉丝"
    assert row["raw_shop_score_text"] == "宝贝质量4.1低 | 物流速度4.8高"


def test_extract_detail_top_record_reads_title_and_price_from_pre_review_hero_blocks():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "03", "detail", "01", 1, "视频", 0.98, 958, 1594, 1040, 1630, "screenshots/03_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
        block("20260423_taobao_search_filtered_recapture", "03", "detail", "01", 2, "图集套装", 0.98, 1066, 1595, 1180, 1630, "screenshots/03_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
        block("20260423_taobao_search_filtered_recapture", "03", "detail", "01", 3, "山东章丘大葱新鲜脆甜", 0.98, 164, 1680, 520, 1720, "screenshots/03_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
        block("20260423_taobao_search_filtered_recapture", "03", "detail", "01", 4, "礼盒装特产蔬菜", 0.98, 164, 1735, 420, 1770, "screenshots/03_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
        block("20260423_taobao_search_filtered_recapture", "03", "detail", "01", 5, "券后￥15.8起补贴优惠共减￥15", 0.98, 44, 1836, 520, 1870, "screenshots/03_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "03", "detail", "01", 6, "已售700+", 0.98, 1017, 1864, 1160, 1898, "screenshots/03_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "03", "detail", "01", 7, "评价·300+", 0.98, 53, 2010, 220, 2040, "screenshots/03_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="03",
        page_type="detail",
        capture_index="01",
        file_name="03_detail_01.jpg",
        relative_path="screenshots/03_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/03/ocr.txt")

    assert row["raw_title"] == "山东章丘大葱新鲜脆甜礼盒装特产蔬菜"
    assert row["raw_price_text"] == "券后￥15.8"
    assert row["raw_sales_text"] == "已售700+"


def test_extract_detail_top_record_strips_embedded_store_prefix_from_title():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "39", "detail", "01", 1, "正宗山东章丘铁杆大葱旗舰店礼盒装新鲜水", 0.98, 161, 1514, 760, 1554, "screenshots/39_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
        block("20260423_taobao_search_filtered_recapture", "39", "detail", "01", 2, "果甜葱产地直销顺丰包邮", 0.98, 60, 1592, 420, 1632, "screenshots/39_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
        block("20260423_taobao_search_filtered_recapture", "39", "detail", "01", 3, "￥43.22", 0.98, 60, 1329, 220, 1364, "screenshots/39_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
        block("20260423_taobao_search_filtered_recapture", "39", "detail", "01", 4, "已售400+", 0.98, 1021, 1332, 1140, 1365, "screenshots/39_detail_01.jpg", band_id=3, band_name="sku", band_top=1260, band_bottom=1760),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="39",
        page_type="detail",
        capture_index="01",
        file_name="39_detail_01.jpg",
        relative_path="screenshots/39_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/39/ocr.txt")

    assert row["raw_title"] == "礼盒装新鲜水果甜葱产地直销顺丰包邮"
    assert row["raw_price_text"] == "￥43.22"


def test_extract_detail_top_record_prefers_sendli_title_in_short_screenshot_window():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 1, "￥128", 0.98, 80, 1320, 220, 1360, "screenshots/05_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 2, "已售200+", 0.98, 980, 1320, 1100, 1360, "screenshots/05_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 3, "淘宝吃货", 0.98, 90, 1560, 220, 1600, "screenshots/05_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 4, "莱芜黑猪五花肉新鲜土猪肉", 0.98, 240, 1560, 760, 1602, "screenshots/05_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 5, "送礼", 0.98, 780, 1560, 860, 1602, "screenshots/05_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 6, "山东济南", 0.98, 90, 2290, 220, 2330, "screenshots/05_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 7, "快递: 免运费", 0.98, 260, 2290, 460, 2330, "screenshots/05_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "05", "detail", "01", 8, "这个位置的长文本不应该被当标题", 0.98, 90, 2380, 700, 2420, "screenshots/05_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="05",
        page_type="detail",
        capture_index="01",
        file_name="05_detail_01.jpg",
        relative_path="screenshots/05_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/05/ocr.txt")

    assert row["raw_title"] == "莱芜黑猪五花肉新鲜土猪肉"


def test_extract_detail_top_record_ignores_sendli_title_outside_short_window():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "06", "detail", "01", 1, "产地优选", 0.98, 90, 1320, 220, 1360, "screenshots/06_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "06", "detail", "01", 2, "不该命中的标题", 0.98, 240, 1320, 620, 1360, "screenshots/06_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "06", "detail", "01", 3, "送礼", 0.98, 640, 1320, 720, 1360, "screenshots/06_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "06", "detail", "01", 4, "山东济南", 0.98, 90, 2280, 220, 2320, "screenshots/06_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "06", "detail", "01", 5, "快递: 免运费", 0.98, 260, 2280, 460, 2320, "screenshots/06_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="06",
        page_type="detail",
        capture_index="01",
        file_name="06_detail_01.jpg",
        relative_path="screenshots/06_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/06/ocr.txt")

    assert row["raw_title"] == ""


def test_merge_detail_group_rows_keeps_title_from_first_detail_only():
    core = load_core_module()
    merged = core.merge_detail_group_rows(
        [
            {
                "brand_slug": "laiwu_heizhu",
                "brand_name": "莱芜黑猪",
                "platform": "taobao",
                "source_session_id": "20260425_laiwu_heizhu_manual",
                "sample_group": "09",
                "screenshot_file": "09_detail_01.jpg",
                "screenshot_path": "screenshots/09_detail_01.jpg",
                "ocr_path": "screens/09/ocr.txt",
                "raw_title": "莱芜黑猪五花肉新鲜土猪肉",
                "raw_shop_platform_badge": "",
                "raw_price_text": "",
                "raw_subsidy_text": "",
                "raw_sales_text": "",
                "raw_delivery_text": "",
                "raw_sku_options_text": "",
                "raw_sku_option_count_text": "",
                "raw_shop_name": "",
                "raw_shop_fans_text": "",
                "raw_shop_score_text": "",
                "raw_shop_product_quality_text": "",
                "raw_shop_logistics_speed_text": "",
                "raw_shop_service_score_text": "",
                "raw_shop_service_guarantee_text": "",
                "raw_service_text": "",
                "top_source_text": "",
                "parser_version": core.PARSER_VERSION,
                "notes": "",
            },
            {
                "brand_slug": "laiwu_heizhu",
                "brand_name": "莱芜黑猪",
                "platform": "taobao",
                "source_session_id": "20260425_laiwu_heizhu_manual",
                "sample_group": "09",
                "screenshot_file": "09_detail_02.jpg",
                "screenshot_path": "screenshots/09_detail_02.jpg",
                "ocr_path": "screens/09/ocr.txt",
                "raw_title": "第二张图里误识别出来的更长标题文本",
                "raw_shop_platform_badge": "",
                "raw_price_text": "",
                "raw_subsidy_text": "",
                "raw_sales_text": "",
                "raw_delivery_text": "",
                "raw_sku_options_text": "",
                "raw_sku_option_count_text": "",
                "raw_shop_name": "",
                "raw_shop_fans_text": "",
                "raw_shop_score_text": "",
                "raw_shop_product_quality_text": "",
                "raw_shop_logistics_speed_text": "",
                "raw_shop_service_score_text": "",
                "raw_shop_service_guarantee_text": "",
                "raw_service_text": "",
                "top_source_text": "",
                "parser_version": core.PARSER_VERSION,
                "notes": "",
            },
        ]
    )

    assert merged["raw_title"] == "莱芜黑猪五花肉新鲜土猪肉"


def test_extract_detail_top_record_uses_shop_anchor_neighborhood_for_shop_name():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "10", "detail", "01", 1, "莱芜黑猪旗舰店", 0.98, 280, 4520, 560, 4560, "screenshots/10_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260425_laiwu_heizhu_manual", "10", "detail", "01", 2, "3.2万粉丝", 0.98, 280, 4590, 440, 4630, "screenshots/10_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260425_laiwu_heizhu_manual", "10", "detail", "01", 3, "关注", 0.98, 470, 4590, 540, 4630, "screenshots/10_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260425_laiwu_heizhu_manual", "10", "detail", "01", 4, "回头客18万", 0.98, 560, 4590, 700, 4630, "screenshots/10_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260425_laiwu_heizhu_manual", "10", "detail", "01", 5, "进店逛逛", 0.98, 220, 5030, 380, 5070, "screenshots/10_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260425_laiwu_heizhu_manual", "10", "detail", "01", 6, "店铺评分超过99%同行", 0.98, 220, 4700, 520, 4740, "screenshots/10_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="10",
        page_type="detail",
        capture_index="01",
        file_name="10_detail_01.jpg",
        relative_path="screenshots/10_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/10/ocr.txt")

    assert row["raw_shop_name"] == "莱芜黑猪旗舰店"


def test_extract_detail_top_record_extracts_shop_name_near_follow_anchor_without_store_suffix():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "18", "detail", "01", 1, "山东大地农产品", 0.98, 120, 4700, 360, 4740, "screenshots/18_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "18", "detail", "01", 2, "+关注", 0.98, 380, 4700, 460, 4740, "screenshots/18_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "18", "detail", "01", 3, "★★★★★4.8366粉丝", 0.98, 120, 4760, 420, 4800, "screenshots/18_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "18", "detail", "01", 4, "服务保障4.8高", 0.98, 120, 4820, 320, 4860, "screenshots/18_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "18", "detail", "01", 5, "进店逛逛", 0.98, 120, 5010, 280, 5050, "screenshots/18_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="18",
        page_type="detail",
        capture_index="01",
        file_name="18_detail_01.jpg",
        relative_path="screenshots/18_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/18/ocr.txt")

    assert row["raw_shop_name"] == "山东大地农产品"


def test_extract_detail_top_record_shop_name_ignores_numeric_noise_and_uses_shop_card_header():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "19", "detail", "01", 1, "山东大地农产品", 0.98, 118, 4700, 360, 4740, "screenshots/19_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "19", "detail", "01", 2, "+关注", 0.98, 386, 4700, 468, 4740, "screenshots/19_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "19", "detail", "01", 3, "44444", 0.98, 118, 4760, 220, 4800, "screenshots/19_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "19", "detail", "01", 4, "★★★★★4.8366粉丝", 0.98, 240, 4760, 470, 4800, "screenshots/19_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "19", "detail", "01", 5, "6年老店", 0.98, 118, 4820, 220, 4860, "screenshots/19_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "19", "detail", "01", 6, "服务保障4.8高", 0.98, 118, 4880, 320, 4920, "screenshots/19_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "19", "detail", "01", 7, "进店逛逛", 0.98, 118, 5040, 280, 5080, "screenshots/19_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="19",
        page_type="detail",
        capture_index="01",
        file_name="19_detail_01.jpg",
        relative_path="screenshots/19_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/19/ocr.txt")

    assert row["raw_shop_name"] == "山东大地农产品"


def test_extract_detail_top_record_extracts_shop_name_from_factory_shop_card_step():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "20", "detail", "01", 1, "淘工厂·食品生鲜特卖场", 0.98, 300, 4581, 760, 4621, "screenshots/20_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "20", "detail", "01", 2, "进店领福利", 0.98, 933, 4604, 1080, 4644, "screenshots/20_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "20", "detail", "01", 3, "良心好货真便宜", 0.98, 307, 4654, 620, 4694, "screenshots/20_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "20", "detail", "01", 4, "3亿用户", 0.98, 328, 4730, 420, 4770, "screenshots/20_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "20", "detail", "01", 5, "1.1亿粉丝", 0.98, 532, 4728, 680, 4768, "screenshots/20_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "20", "detail", "01", 6, "近1年180万回头客", 0.98, 758, 4730, 980, 4770, "screenshots/20_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="20",
        page_type="detail",
        capture_index="01",
        file_name="20_detail_01.jpg",
        relative_path="screenshots/20_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/20/ocr.txt")

    assert row["raw_shop_name"] == "淘工厂·食品生鲜特卖场"


def test_extract_detail_top_record_extracts_shop_name_from_farm_shop_card_step():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "21", "detail", "01", 1, "淘宝农场", 0.98, 100, 4250, 260, 4290, "screenshots/21_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "21", "detail", "01", 2, "进店领红包", 0.98, 300, 4250, 450, 4290, "screenshots/21_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "21", "detail", "01", 3, "农场直发·快递到家", 0.98, 100, 4315, 420, 4355, "screenshots/21_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "21", "detail", "01", 4, "先用后付|坏单包退|极速退款", 0.98, 100, 4380, 520, 4420, "screenshots/21_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "21", "detail", "01", 5, "最高可领每日72元红包", 0.98, 100, 4445, 420, 4485, "screenshots/21_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "21", "detail", "01", 6, "下单满10元返12元", 0.98, 700, 4445, 980, 4485, "screenshots/21_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260423_taobao_search_filtered_recapture", "21", "detail", "01", 7, "店铺推荐", 0.98, 61, 4612, 220, 4652, "screenshots/21_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="21",
        page_type="detail",
        capture_index="01",
        file_name="21_detail_01.jpg",
        relative_path="screenshots/21_detail_01.jpg",
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        platform="taobao",
        source_batch="20260423_taobao_search_filtered_recapture",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/21/ocr.txt")

    assert row["raw_shop_name"] == "淘宝农场"


def test_extract_detail_top_record_accepts_suffix_block_containing_sendli_and_merges_two_lines():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "12", "detail", "01", 1, "淘宝吃货", 0.98, 180, 1890, 320, 1930, "screenshots/12_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "12", "detail", "01", 2, "山东特产莱芜口镇香肠风干肠腊肠猪肉肠", 0.98, 340, 1890, 980, 1932, "screenshots/12_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "12", "detail", "01", 3, "手工灌肠250g真空熟食咸味", 0.98, 70, 1975, 620, 2015, "screenshots/12_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "12", "detail", "01", 4, "兰送礼", 0.98, 1230, 1980, 1310, 2020, "screenshots/12_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "12", "detail", "01", 5, "预计今天发货，后天送达", 0.98, 140, 2290, 430, 2330, "screenshots/12_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "12", "detail", "01", 6, "山东泰安丨快递：免运费", 0.98, 730, 2290, 1040, 2330, "screenshots/12_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="12",
        page_type="detail",
        capture_index="01",
        file_name="12_detail_01.jpg",
        relative_path="screenshots/12_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/12/ocr.txt")

    assert row["raw_title"] == "山东特产莱芜口镇香肠风干肠腊肠猪肉肠手工灌肠250g真空熟食咸味"


def test_extract_detail_top_record_allows_title_near_lower_edge_of_window():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "13", "detail", "01", 1, "淘宝吃货", 0.98, 180, 2120, 320, 2160, "screenshots/13_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "13", "detail", "01", 2, "净香园无淀粉风干腊肠手工纯猪肉南", 0.98, 390, 2118, 980, 2160, "screenshots/13_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "13", "detail", "01", 3, "肠开袋即食山东特产莱芜香肠", 0.98, 70, 2203, 620, 2244, "screenshots/13_detail_01.jpg"),
        block("20260425_laiwu_heizhu_manual", "13", "detail", "01", 4, "兰送礼", 0.98, 1231, 2204, 1310, 2245, "screenshots/13_detail_01.jpg"),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="13",
        page_type="detail",
        capture_index="01",
        file_name="13_detail_01.jpg",
        relative_path="screenshots/13_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/13/ocr.txt")

    assert row["raw_title"] == "净香园无淀粉风干腊肠手工纯猪肉南肠开袋即食山东特产莱芜香肠"


def test_extract_detail_top_record_falls_back_to_prefix_line_when_sendli_missing():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "14", "detail", "01", 1, "淘宝吃货", 0.98, 182, 1980, 322, 2020, "screenshots/14_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2250),
        block("20260425_laiwu_heizhu_manual", "14", "detail", "01", 2, "莱芜香肠山东黑土猪风干自制即食农家", 0.98, 340, 1980, 980, 2022, "screenshots/14_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2250),
        block("20260425_laiwu_heizhu_manual", "14", "detail", "01", 3, "南肠腊肠腊肉新上麻辣500克", 0.98, 70, 2062, 620, 2103, "screenshots/14_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2250),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="14",
        page_type="detail",
        capture_index="01",
        file_name="14_detail_01.jpg",
        relative_path="screenshots/14_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/14/ocr.txt")

    assert row["raw_title"] == "莱芜香肠山东黑土猪风干自制即食农家南肠腊肠腊肉新上麻辣500克"


def test_extract_detail_top_record_falls_back_to_factory_prefix_without_sendli():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "15", "detail", "01", 1, "淘工厂", 0.98, 182, 1965, 300, 2005, "screenshots/15_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2250),
        block("20260425_laiwu_heizhu_manual", "15", "detail", "01", 2, "100%纯肉莱芜口镇香肠肉肠肉香四溢即", 0.98, 320, 1965, 980, 2006, "screenshots/15_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2250),
        block("20260425_laiwu_heizhu_manual", "15", "detail", "01", 3, "食一始于清道光年间五香风干", 0.98, 70, 2048, 620, 2089, "screenshots/15_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2250),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="15",
        page_type="detail",
        capture_index="01",
        file_name="15_detail_01.jpg",
        relative_path="screenshots/15_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/15/ocr.txt")

    assert row["raw_title"] == "100%纯肉莱芜口镇香肠肉肠肉香四溢即食一始于清道光年间五香风干"


def test_extract_detail_top_record_allows_prefix_block_after_title_text_without_sendli():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "16", "detail", "01", 1, "莱芜香肠山东黑土猪风干自制即食农家", 0.98, 70, 2230, 760, 2270, "screenshots/16_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2350),
        block("20260425_laiwu_heizhu_manual", "16", "detail", "01", 2, "产地优选", 0.98, 840, 2230, 980, 2270, "screenshots/16_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2350),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="16",
        page_type="detail",
        capture_index="01",
        file_name="16_detail_01.jpg",
        relative_path="screenshots/16_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/16/ocr.txt")

    assert row["raw_title"] == "莱芜香肠山东黑土猪风干自制即食农家"


def test_extract_detail_top_record_can_extend_second_line_from_full_context_when_title_focus_misses_it():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260425_laiwu_heizhu_manual", "17", "detail", "01", 1, "莱芜香肠山东黑土猪风干自制即食农家", 0.98, 280, 2254, 980, 2294, "screenshots/17_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2350),
        block("20260425_laiwu_heizhu_manual", "17", "detail", "01", 2, "产地优选", 0.98, 71, 2262, 220, 2302, "screenshots/17_detail_01.jpg", band_id=5, band_name="title_focus", band_top=1850, band_bottom=2350),
        block("20260425_laiwu_heizhu_manual", "17", "detail", "01", 3, "南肠腊肠腊肉新上麻辣500克", 0.98, 68, 2336, 620, 2377, "screenshots/17_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
        block("20260425_laiwu_heizhu_manual", "17", "detail", "01", 4, "山东·肉肠", 0.98, 87, 2457, 260, 2496, "screenshots/17_detail_01.jpg", band_id=4, band_name="shop", band_top=1760, band_bottom=5200),
    ]
    record = core.ScreenshotManifestRecord(
        sample_group="17",
        page_type="detail",
        capture_index="01",
        file_name="17_detail_01.jpg",
        relative_path="screenshots/17_detail_01.jpg",
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    row = core.extract_detail_top_record(record, blocks, ocr_path="screens/17/ocr.txt")

    assert row["raw_title"] == "莱芜香肠山东黑土猪风干自制即食农家南肠腊肠腊肉新上麻辣500克"


def test_build_detail_bands_keeps_top_2400_and_emits_four_named_bands():
    core = load_core_module()
    bands = core.build_detail_bands(image_width=750, image_height=4000, top_height=core.TOP_HEIGHT)

    assert core.TOP_HEIGHT == 2400
    assert [band.band_name for band in bands] == ["title_price", "service", "sku", "shop"]
    assert [band.band_index for band in bands] == [1, 2, 3, 4]
    assert [band.band_top for band in bands] == [0, 980, 1260, 1760]
    assert [band.band_bottom for band in bands] == [980, 1260, 1760, 2400]


def test_build_detail_bands_clips_bottoms_to_small_image_height():
    core = load_core_module()

    bands = core.build_detail_bands(image_width=750, image_height=1500, top_height=2400)

    assert [band.band_name for band in bands] == ["title_price", "service", "sku", "shop"]
    assert all(band.band_bottom <= 1500 for band in bands)
    assert bands[-1].band_bottom == 1500


def test_adjust_band_edge_prefers_low_density_rows_within_bounds():
    core = load_core_module()
    row_density_lookup = {
        940: 1,
        960: 10,
        989: 1,
        995: 4,
        1010: 0,
    }

    adjusted = core.adjust_band_edge(
        nominal_edge=980,
        min_edge=960,
        max_edge=1000,
        row_density_lookup=row_density_lookup,
    )

    assert adjusted == 989


def test_refine_detail_bands_adjusts_shared_edges_toward_density_valleys():
    core = load_core_module()
    initial_bands = core.build_detail_bands(image_width=750, image_height=4000, top_height=core.TOP_HEIGHT)
    row_density_lookup = {
        940: 9,
        980: 12,
        1000: 2,
        1210: 7,
        1260: 10,
        1295: 1,
        1710: 6,
        1760: 9,
        1732: 2,
    }

    refined = core.refine_detail_bands(initial_bands, row_density_lookup, tolerance=80)

    assert [band.band_name for band in refined] == ["title_price", "service", "sku", "shop"]
    assert [band.band_top for band in refined] == [0, 1000, 1295, 1732]
    assert [band.band_bottom for band in refined] == [1000, 1295, 1732, 2400]


def test_write_outputs_creates_blocks_detail_rows_ocr_text_and_metadata(tmp_path: Path):
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 1, "券后￥28.47", 0.99, 20, 920, 220, 970, "screenshots/01_detail_01.jpg"),
        block("20260423_taobao_search_filtered_recapture", "01", "detail", "01", 2, "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97, 20, 990, 710, 1060, "screenshots/01_detail_01.jpg"),
    ]
    detail_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "screenshot_file": "01_detail_01.jpg",
            "screenshot_path": "screenshots/01_detail_01.jpg",
            "ocr_path": "screens/01/ocr.txt",
            "raw_title": "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头",
            "raw_shop_platform_badge": "天猫",
            "raw_price_text": "券后￥28.47",
            "raw_subsidy_text": "",
            "raw_sales_text": "",
            "raw_delivery_text": "",
            "raw_sku_options_text": "1斤 特级去皮... | 2斤 特级去皮...",
            "raw_sku_option_count_text": "共5款",
            "raw_shop_name": "",
            "raw_shop_fans_text": "",
            "raw_shop_score_text": "",
            "raw_shop_product_quality_text": "",
            "raw_shop_logistics_speed_text": "",
            "raw_shop_service_score_text": "",
            "raw_shop_service_guarantee_text": "",
            "raw_service_text": "",
            "top_source_text": "券后￥28.47 | 山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头",
            "parser_version": "taobao_detail_top_ocr_v1",
            "notes": "missing_shop",
        }
    ]

    written = core.write_ocr_outputs(
        output_dir=tmp_path / "detail_top" / "20260423_taobao_search_filtered_recapture",
        ocr_blocks=blocks,
        detail_rows=detail_rows,
        metadata={
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "brand_slug": "zhangqiu_dacong",
            "ocr_engine": "rapidocr_onnxruntime",
            "detail_image_count": 1,
        },
    )

    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    detail_csv_rows = list(csv.DictReader(written.detail_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))
    ocr_text = (written.detail_csv.parent / "screens" / "01" / "ocr.txt").read_text(encoding="utf-8")

    assert block_rows[0]["text"] == "券后￥28.47"
    assert block_rows[0]["source_detail_image"] == "screenshots/01_detail_01.jpg"
    assert block_rows[0]["band_name"] == "title_price"
    assert detail_csv_rows[0]["raw_price_text"] == "券后￥28.47"
    assert detail_csv_rows[0]["notes"] == "missing_shop"
    assert metadata["brand_slug"] == "zhangqiu_dacong"
    assert "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头" in ocr_text


def test_merge_detail_group_rows_prefers_more_complete_values_across_pages():
    core = load_core_module()

    merged = core.merge_detail_group_rows(
        [
            {
                "brand_slug": "laiwu_heizhu",
                "brand_name": "莱芜黑猪",
                "platform": "taobao",
                "source_session_id": "20260425_laiwu_heizhu_manual",
                "sample_group": "01",
                "screenshot_file": "01_detail_01.jpg",
                "screenshot_path": "screenshots/01_detail_01.jpg",
                "ocr_path": "screens/01/ocr.txt",
                "raw_title": "莱芜黑猪礼盒装",
                "raw_shop_platform_badge": "",
                "raw_price_text": "券后￥128",
                "raw_subsidy_text": "",
                "raw_sales_text": "",
                "raw_delivery_text": "",
                "raw_sku_options_text": "",
                "raw_sku_option_count_text": "",
                "raw_shop_name": "",
                "raw_shop_fans_text": "",
                "raw_shop_score_text": "",
                "raw_shop_product_quality_text": "",
                "raw_shop_logistics_speed_text": "",
                "raw_shop_service_score_text": "",
                "raw_shop_service_guarantee_text": "",
                "raw_service_text": "",
                "top_source_text": "莱芜黑猪礼盒装 | 券后￥128",
                "parser_version": "taobao_detail_top_ocr_v1",
                "notes": "missing_shop",
            },
            {
                "brand_slug": "laiwu_heizhu",
                "brand_name": "莱芜黑猪",
                "platform": "taobao",
                "source_session_id": "20260425_laiwu_heizhu_manual",
                "sample_group": "01",
                "screenshot_file": "01_detail_02.jpg",
                "screenshot_path": "screenshots/01_detail_02.jpg",
                "ocr_path": "screens/01/ocr.txt",
                "raw_title": "",
                "raw_shop_platform_badge": "淘宝",
                "raw_price_text": "",
                "raw_subsidy_text": "",
                "raw_sales_text": "已售200+",
                "raw_delivery_text": "山东济南 | 快递: 免运费",
                "raw_sku_options_text": "",
                "raw_sku_option_count_text": "",
                "raw_shop_name": "莱芜黑猪旗舰店",
                "raw_shop_fans_text": "1.2万粉丝",
                "raw_shop_score_text": "",
                "raw_shop_product_quality_text": "",
                "raw_shop_logistics_speed_text": "",
                "raw_shop_service_score_text": "",
                "raw_shop_service_guarantee_text": "",
                "raw_service_text": "",
                "top_source_text": "淘宝 | 已售200+ | 莱芜黑猪旗舰店",
                "parser_version": "taobao_detail_top_ocr_v1",
                "notes": "missing_price; missing_title",
            },
        ]
    )

    assert merged["screenshot_file"] == "01_detail_01.jpg"
    assert merged["raw_title"] == "莱芜黑猪礼盒装"
    assert merged["raw_price_text"] == "券后￥128"
    assert merged["raw_shop_platform_badge"] == "淘宝"
    assert merged["raw_sales_text"] == "已售200+"
    assert merged["raw_delivery_text"] == "山东济南 | 快递: 免运费"
    assert merged["raw_shop_name"] == "莱芜黑猪旗舰店"
    assert merged["raw_shop_fans_text"] == "1.2万粉丝"
    assert "莱芜黑猪礼盒装" in merged["top_source_text"]
    assert "莱芜黑猪旗舰店" in merged["top_source_text"]
    assert merged["notes"] == ""
