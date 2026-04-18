from __future__ import annotations

import importlib
from pathlib import Path

import pandas as pd


core = importlib.import_module("scripts.pinduoduo.04_build_detail_targets_core")


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


def test_build_targets_combines_analysis_and_review_samples(tmp_path):
    clean_dir = tmp_path / "data/brands/tengzhou_malingshu/pipelines/pinduoduo/listings/02_clean"
    write_csv(
        clean_dir / "pinduoduo_analysis_sample.csv",
        [
            {
                "brand_slug": "tengzhou_malingshu",
                "platform": "pinduoduo",
                "session_id": "s1",
                "screen_index": "1",
                "card_index": "2",
                "raw_title": "山东滕州黄皮土豆",
                "clean_title": "山东滕州黄皮土豆",
                "raw_price_text": "￥9.9",
                "price_value": "9.9",
                "origin_confidence": "title_local_geo",
                "exclude_reason": "",
                "product_form": "fresh",
                "screenshot_path": "screen.png",
                "xml_path": "window.xml",
                "ocr_path": "",
                "card_bounds": "[0,0][100,100]",
            }
        ],
    )
    write_csv(
        clean_dir / "pinduoduo_review_sample.csv",
        [
            {
                "brand_slug": "tengzhou_malingshu",
                "platform": "pinduoduo",
                "session_id": "s2",
                "screen_index": "3",
                "card_index": "1",
                "raw_title": "山东黄皮土豆",
                "clean_title": "山东黄皮土豆",
                "raw_price_text": "￥12.8",
                "price_value": "12.8",
                "origin_confidence": "review_needed",
                "exclude_reason": "missing_required_local_geo_keyword",
                "product_form": "fresh",
                "screenshot_path": "review_screen.png",
                "xml_path": "review_window.xml",
                "ocr_path": "",
                "card_bounds": "[1,1][101,101]",
            }
        ],
    )

    output_path = tmp_path / "targets.csv"
    result = core.build_detail_targets(
        brand_slug="tengzhou_malingshu",
        clean_dir=clean_dir,
        output_path=output_path,
    )

    assert result == output_path
    targets = pd.read_csv(output_path, encoding="utf-8-sig", keep_default_na=False)
    assert list(targets["source_sample"]) == ["review", "analysis"]
    assert list(targets["target_id"]) == [
        "tengzhou_malingshu_pdd_review_000001",
        "tengzhou_malingshu_pdd_analysis_000001",
    ]
    assert targets.loc[0, "target_status"] == "pending"
    assert targets.loc[0, "source_screenshot_path"] == "review_screen.png"
    assert targets.loc[0, "source_card_bounds"] == "[1,1][101,101]"


def test_build_targets_handles_missing_review_file(tmp_path):
    clean_dir = tmp_path / "clean"
    write_csv(
        clean_dir / "pinduoduo_analysis_sample.csv",
        [
            {
                "brand_slug": "yicheng_shiliu",
                "platform": "pinduoduo",
                "raw_title": "美果来石榴汁",
                "clean_title": "美果来石榴汁",
            }
        ],
    )

    output_path = tmp_path / "targets.csv"
    core.build_detail_targets(brand_slug="yicheng_shiliu", clean_dir=clean_dir, output_path=output_path)

    targets = pd.read_csv(output_path, encoding="utf-8-sig", keep_default_na=False)
    assert list(targets["source_sample"]) == ["analysis"]
    assert targets.loc[0, "target_id"] == "yicheng_shiliu_pdd_analysis_000001"
    assert targets.loc[0, "target_notes"] == ""


def test_default_paths_follow_pipeline_layout(tmp_path):
    cli = importlib.import_module("scripts.pinduoduo.04_build_detail_targets")

    assert cli.default_clean_dir(tmp_path, "yicheng_shiliu") == (
        tmp_path / "data/brands/yicheng_shiliu/pipelines/pinduoduo/listings/02_clean"
    )
    assert cli.default_output_path(tmp_path, "yicheng_shiliu") == (
        tmp_path / "data/brands/yicheng_shiliu/pipelines/pinduoduo/listings/03_targets/pinduoduo_detail_targets.csv"
    )
