from __future__ import annotations

import csv
import importlib.util
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/07_build_comment_research_tables.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.comment_research_tables_cli_module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_comment_csv(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "brand_slug",
                "brand_name",
                "platform",
                "source_session_id",
                "sample_group",
                "detail_title_text",
                "detail_shop_name",
                "raw_comment_text",
                "raw_comment_time_text",
                "raw_sku_text",
                "raw_seller_reply_text",
                "comment_id",
                "screenshot_path",
                "ocr_path",
            ],
        )
        writer.writeheader()
        writer.writerow(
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
        )


def write_detail_csv(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "brand_slug",
                "brand_name",
                "platform",
                "source_session_id",
                "sample_group",
                "raw_title",
                "raw_shop_name",
                "raw_delivery_text",
                "raw_service_text",
                "raw_price_text",
                "screenshot_path",
                "ocr_path",
            ],
        )
        writer.writeheader()
        writer.writerow(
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
        )


def test_run_build_writes_comment_master_and_detail_evidence(tmp_path: Path):
    module = load_cli_module()
    comment_csv = tmp_path / "taobao_comment_raw_ocr.csv"
    detail_csv = tmp_path / "taobao_detail_top_raw_ocr.csv"
    output_root = tmp_path / "research"
    write_comment_csv(comment_csv)
    write_detail_csv(detail_csv)

    outputs = module.run_build(
        module.parse_args(
            [
                "--comment-csv",
                str(comment_csv),
                "--detail-csv",
                str(detail_csv),
                "--output-root",
                str(output_root),
            ]
        )
    )

    assert outputs["comment_master_csv"].exists()
    assert outputs["detail_evidence_csv"].exists()
    assert outputs["brand_research_sample_csv"].exists()
    assert outputs["delivery_comment_master_csv"].exists()
