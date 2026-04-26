from __future__ import annotations

import importlib.util
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/07_build_comment_research_tables_core.py"


def load_core_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.comment_research_tables_core_module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_build_comment_master_rows_keeps_comment_text_and_detail_context():
    core = load_core_module()

    comment_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "detail_title_text": "山东章丘大葱新鲜现挖",
            "detail_shop_name": "绿参食品专营店",
            "raw_comment_text": "葱很新鲜，味道不错",
            "raw_comment_time_text": "2026-04-21",
            "raw_sku_text": "规格: 5斤",
            "raw_seller_reply_text": "",
            "comment_id": "zhangqiu_dacong_01_001",
            "screenshot_path": "comments/01_comment_01.jpg",
            "ocr_path": "screens/01/ocr.txt",
        }
    ]

    result = core.build_comment_master_rows(comment_rows)

    assert result == [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "comment_id": "zhangqiu_dacong_01_001",
            "detail_title_text": "山东章丘大葱新鲜现挖",
            "detail_shop_name": "绿参食品专营店",
            "comment_text": "葱很新鲜，味道不错",
            "comment_time_text": "2026-04-21",
            "sku_text": "规格: 5斤",
            "seller_reply_text": "",
            "screenshot_path": "comments/01_comment_01.jpg",
            "ocr_path": "screens/01/ocr.txt",
        }
    ]


def test_build_detail_evidence_rows_extracts_brand_expression_fields():
    core = load_core_module()

    detail_rows = [
        {
            "brand_slug": "zhangqiu_dacong",
            "brand_name": "章丘大葱",
            "platform": "taobao",
            "source_session_id": "20260423_taobao_search_filtered_recapture",
            "sample_group": "01",
            "raw_title": "山东章丘大葱新鲜现挖",
            "raw_shop_name": "绿参食品专营店",
            "raw_delivery_text": "山东济南发货",
            "raw_service_text": "坏单包退",
            "raw_price_text": "券后￥28.47",
            "screenshot_path": "detail/01_detail_01.jpg",
            "ocr_path": "screens/01/summary.txt",
        }
    ]

    result = core.build_detail_evidence_rows(detail_rows)

    assert result[0]["origin_text"] == "山东济南发货"
    assert result[0]["service_text"] == "坏单包退"
    assert result[0]["price_text"] == "券后￥28.47"
