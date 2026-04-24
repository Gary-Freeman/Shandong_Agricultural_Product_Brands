from __future__ import annotations

import csv
import importlib
import json
from pathlib import Path


def load_core_module():
    return importlib.import_module("scripts.taobao.05_extract_detail_top_from_screenshots_ocr_core")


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
