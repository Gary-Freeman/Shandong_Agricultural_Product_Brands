from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path


def load_core_module():
    return importlib.import_module("scripts.pinduoduo.03_recover_listings_from_screens_ocr_core")


def test_ocr_result_to_blocks_normalizes_geometry_and_filters_confidence():
    core = load_core_module()

    blocks = core.ocr_result_to_blocks(
        screen_index=3,
        ocr_result=[
            [[[30.2, 902.7], [482.8, 902.1], [482.5, 941.6], [30.1, 941.2]], " 博山碧玉 ", 0.98],
            [[[20, 1033], [345, 1033], [345, 1079], [20, 1079]], "￥199", 0.30],
        ],
        min_confidence=0.5,
    )

    assert len(blocks) == 1
    assert blocks[0].screen_index == 3
    assert blocks[0].block_index == 1
    assert blocks[0].text == "博山碧玉"
    assert blocks[0].confidence == 0.98
    assert blocks[0].bounds == "[30,902][483,942]"


def test_extract_listing_cards_from_ocr_blocks_anchors_titles_to_price_rows():
    core = load_core_module()
    block = core.OcrBlock
    blocks = [
        block(1, 1, "商品·山东淄博博山猕猴桃", 0.99, 158, 122, 790, 171),
        block(1, 2, "综合?", 0.86, 44, 257, 163, 306),
        block(1, 3, "博山碧玉绿心猕猴桃当季", 0.98, 30, 902, 482, 941),
        block(1, 4, "最后4件！坏了包赔", 0.99, 34, 964, 362, 1003),
        block(1, 5, "￥199已抢119斤", 0.96, 20, 1033, 345, 1079),
        block(1, 6, "产地果园直发", 0.99, 550, 1532, 857, 1582),
        block(1, 7, "正宗徐香绿心猕猴桃", 0.98, 564, 1593, 1053, 1643),
        block(1, 8, "【硬果可吃】", 0.99, 590, 1671, 799, 1714),
        block(1, 9, "厂正宗陕西绿", 0.92, 782, 1673, 1022, 1713),
        block(1, 10, "24小时内30+人拼单坏了包赔", 0.99, 568, 1735, 1047, 1776),
        block(1, 11, "￥23.38本店已拼74.3万+件", 0.98, 567, 1806, 1030, 1851),
    ]

    cards = core.extract_listing_cards_from_ocr_blocks(
        blocks,
        brand_slug="boshan_mihoutao",
        search_keyword="山东 淄博 博山 猕猴桃",
        session_id="20260417_193419_boshan_mihoutao",
        screen_index=1,
        screenshot_path="screens/0001/screen.png",
        ocr_path="screens/0001/ocr.txt",
        capture_time="2026-04-17T19:34:19+08:00",
    )

    assert [card["raw_title"] for card in cards] == [
        "博山碧玉绿心猕猴桃当季",
        "正宗徐香绿心猕猴桃 【硬果可吃】 厂正宗陕西绿",
    ]
    assert [card["raw_price_text"] for card in cards] == ["￥ 199", "￥ 23.38"]
    assert cards[0]["raw_service_text"] == "坏了包赔"
    assert cards[1]["raw_service_text"] == "坏了包赔"
    assert "产地果园直发" not in cards[1]["raw_title"]
    assert all(card["parser_version"] == "pdd_listing_ocr_v1" for card in cards)
    assert all(card["xml_path"] == "" for card in cards)
    assert all(card["ocr_path"] == "screens/0001/ocr.txt" for card in cards)


def test_write_recovery_outputs_creates_independent_ocr_files(tmp_path):
    core = load_core_module()
    block = core.OcrBlock
    blocks = [block(1, 1, "博山碧玉绿心猕猴桃当季", 0.98, 30, 902, 482, 941)]
    cards = [
        {
            "brand_slug": "boshan_mihoutao",
            "platform": "pinduoduo",
            "search_keyword": "山东 淄博 博山 猕猴桃",
            "session_id": "20260417_193419_boshan_mihoutao",
            "screen_index": 1,
            "card_index": 1,
            "raw_title": "博山碧玉绿心猕猴桃当季",
            "raw_price_text": "￥ 199",
            "raw_heat_text": "",
            "raw_service_text": "",
            "source_text": "博山碧玉绿心猕猴桃当季 | ￥199",
            "title_bounds": "[30,902][482,941]",
            "card_bounds": "[30,902][482,1079]",
            "screenshot_path": "screens/0001/screen.png",
            "xml_path": "",
            "ocr_path": "screens/0001/ocr.txt",
            "capture_time": "2026-04-17T19:34:19+08:00",
            "parser_version": "pdd_listing_ocr_v1",
            "notes": "ocr_recovered_from_screen",
        }
    ]

    output_dir = tmp_path / "ocr_recovered" / "20260417_193419_boshan_mihoutao"
    written = core.write_recovery_outputs(
        output_dir=output_dir,
        ocr_blocks=blocks,
        cards=cards,
        metadata={
            "source_session_id": "20260417_193419_boshan_mihoutao",
            "brand_slug": "boshan_mihoutao",
        },
    )

    assert written.blocks_csv == output_dir / "ocr_text_by_screen.csv"
    assert written.raw_csv == output_dir / "pinduoduo_listings_raw_ocr.csv"
    assert written.metadata_json == output_dir / "metadata.json"
    assert written.blocks_csv.exists()
    assert written.raw_csv.exists()
    assert json.loads(written.metadata_json.read_text(encoding="utf-8"))["brand_slug"] == "boshan_mihoutao"

    raw_rows = list(csv.DictReader(written.raw_csv.open(encoding="utf-8-sig")))
    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    assert raw_rows[0]["raw_title"] == "博山碧玉绿心猕猴桃当季"
    assert block_rows[0]["text"] == "博山碧玉绿心猕猴桃当季"
