from __future__ import annotations

import csv
import importlib
from pathlib import Path

import pandas as pd
import pytest


def _core_module():
    return importlib.import_module("scripts.pinduoduo.02_clean_boshan_mihoutao_listings_core")


def _base_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "brand_slug": "boshan_mihoutao",
        "platform": "pinduoduo",
        "search_keyword": "山东 淄博 博山 猕猴桃",
        "session_id": "20260417_193419_boshan_mihoutao",
        "screen_index": 1,
        "card_index": 1,
        "raw_title": "博山碧玉绿心猕猴桃当季",
        "raw_price_text": "￥ 199",
        "raw_heat_text": "￥199已抢119斤",
        "raw_service_text": "坏了包赔",
        "source_text": "title",
        "title_bounds": "[0,0][100,100]",
        "card_bounds": "[0,0][100,100]",
        "screenshot_path": "screens/0001/screen.png",
        "xml_path": "",
        "ocr_path": "screens/0001/ocr.txt",
        "capture_time": "2026-04-17T19:34:19+08:00",
        "parser_version": "pdd_listing_ocr_v1",
        "notes": "ocr_recovered_from_screen",
    }
    row.update(overrides)
    return row


def test_clean_text_normalize_title_and_parse_price():
    core = _core_module()

    assert core.clean_text("  博山  碧玉\n猕猴桃\t") == "博山 碧玉 猕猴桃"
    assert core.clean_text(None) == ""
    assert core.normalize_title("【博山碧玉】绿心猕猴桃（当季）") == "博山碧玉绿心猕猴桃当季"
    assert core.parse_price("￥199已抢119斤") == pytest.approx(199.0)
    assert core.parse_price("券后 ￥ 202.31") == pytest.approx(202.31)
    assert core.parse_price("包邮") is None


def test_write_csv_strict_uses_utf8_sig(tmp_path):
    write_csv_strict = _core_module().write_csv_strict

    path = tmp_path / "out.csv"
    write_csv_strict(pd.DataFrame([{"a": 1, "b": "博山碧玉猕猴桃"}]), path)

    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [{"a": "1", "b": "博山碧玉猕猴桃"}]


def test_build_clean_outputs_keeps_biyu_but_not_xuxiang_and_excludes_seedlings(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                screen_index=1,
                card_index=1,
                raw_title="博山碧玉绿心猕猴桃当季",
                raw_price_text="￥199已抢119斤",
                raw_heat_text="￥199已抢119斤",
                capture_time="2026-04-17T19:34:19+08:00",
            ),
            _base_row(
                screen_index=2,
                card_index=1,
                raw_title="博山碧玉绿心猕猴桃当季",
                raw_price_text="￥199已抢119斤",
                raw_heat_text="",
                raw_service_text="",
                capture_time="2026-04-17T19:35:19+08:00",
            ),
            _base_row(
                screen_index=1,
                card_index=4,
                raw_title="实惠新鲜现摘博山碧玉绿",
                raw_price_text="券后 ￥ 202.31",
                capture_time="2026-04-17T19:34:19+08:00",
            ),
            _base_row(
                screen_index=9,
                card_index=1,
                raw_title="碧玉鲜果新鲜现摘当季绿心果",
                raw_price_text="￥88",
                capture_time="2026-04-17T19:42:19+08:00",
            ),
            _base_row(
                screen_index=4,
                card_index=4,
                raw_title="【甜爆了】 正宗绿心猕猴",
                raw_price_text="券后 ￥ 2.01",
                capture_time="2026-04-17T19:37:19+08:00",
            ),
            _base_row(
                screen_index=5,
                card_index=3,
                raw_title="【周至徐香】陕西徐香猕 5053人收藏",
                raw_price_text="￥9.8",
                capture_time="2026-04-17T19:38:19+08:00",
            ),
            _base_row(
                screen_index=18,
                card_index=2,
                raw_title="正宗陕西绿心猕猴桃香甜",
                raw_price_text="券后 ￥ 2.01",
                capture_time="2026-04-17T19:39:19+08:00",
            ),
            _base_row(
                screen_index=21,
                card_index=1,
                raw_title="正宗徐香绿心猕猴桃",
                raw_price_text="￥23.38",
                capture_time="2026-04-17T19:40:19+08:00",
            ),
            _base_row(
                screen_index=22,
                card_index=1,
                raw_title="山东徐香绿心猕猴桃新鲜现摘",
                raw_price_text="￥39.9",
                capture_time="2026-04-17T19:40:29+08:00",
            ),
            _base_row(
                screen_index=14,
                card_index=2,
                raw_title="奇异耐寒绿心南北方嫁接 博山爬藤一号果苗猕猴桃",
                raw_price_text="￥2.11",
                capture_time="2026-04-17T19:41:19+08:00",
            ),
            _base_row(
                screen_index=35,
                card_index=4,
                raw_title="绿魁软枣猕猴桃苗公",
                raw_price_text="￥6.79",
                capture_time="2026-04-17T19:42:29+08:00",
            ),
            _base_row(
                screen_index=30,
                card_index=1,
                raw_title="【甜爆了】 夏日优惠",
                raw_price_text="券后 ￥ 2.01",
                capture_time="2026-04-17T19:43:19+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    assert (tmp_path / "pinduoduo_cleaned_full.csv").exists()
    assert (tmp_path / "pinduoduo_analysis_sample.csv").exists()
    assert (tmp_path / "pinduoduo_exclusion_sample.csv").exists()
    assert len(full_df) == 12
    assert set(analysis_df["raw_title"]) == {
        "博山碧玉绿心猕猴桃当季",
        "实惠新鲜现摘博山碧玉绿",
        "碧玉鲜果新鲜现摘当季绿心果",
    }

    kept = analysis_df.loc[analysis_df["raw_title"] == "博山碧玉绿心猕猴桃当季"].iloc[0]
    assert kept["price_value"] == pytest.approx(199.0)
    assert kept["duplicate_count"] == 2
    assert kept["is_duplicate_kept"] == 1
    assert kept["has_mihoutao"] == 1
    assert kept["has_boshan"] == 1
    assert kept["has_biyu"] == 1
    assert kept["has_required_product"] == 1
    assert kept["has_required_geo"] == 1
    assert kept["is_relevant_title"] == 1

    duplicate = full_df.loc[
        (full_df["raw_title"] == "博山碧玉绿心猕猴桃当季") & full_df["dedupe_rank"].eq(2)
    ].iloc[0]
    assert duplicate["exclude_reason"] == "duplicate"
    assert duplicate["is_duplicate_kept"] == 0

    biyu_truncated = analysis_df.loc[analysis_df["raw_title"] == "实惠新鲜现摘博山碧玉绿"].iloc[0]
    assert biyu_truncated["has_biyu"] == 1
    assert biyu_truncated["has_required_product"] == 1
    assert biyu_truncated["has_required_geo"] == 1

    biyu_only = analysis_df.loc[analysis_df["raw_title"] == "碧玉鲜果新鲜现摘当季绿心果"].iloc[0]
    assert biyu_only["has_mihoutao"] == 0
    assert biyu_only["has_biyu"] == 1
    assert biyu_only["has_required_product"] == 1
    assert biyu_only["has_required_geo"] == 1

    xuxiang_only = full_df.loc[full_df["raw_title"] == "正宗徐香绿心猕猴桃"].iloc[0]
    assert xuxiang_only["has_xuxiang"] == 1
    assert xuxiang_only["has_required_product"] == 1
    assert xuxiang_only["has_required_geo"] == 0
    assert xuxiang_only["exclude_reason"] == "xuxiang_variety"

    shandong_xuxiang = full_df.loc[full_df["raw_title"] == "山东徐香绿心猕猴桃新鲜现摘"].iloc[0]
    assert shandong_xuxiang["has_xuxiang"] == 1
    assert shandong_xuxiang["has_required_geo"] == 1
    assert shandong_xuxiang["exclude_reason"] == "xuxiang_variety"

    other_origin = full_df.loc[full_df["raw_title"] == "【周至徐香】陕西徐香猕 5053人收藏"].iloc[0]
    assert other_origin["has_xuxiang"] == 1
    assert other_origin["has_other_origin"] == 1
    assert other_origin["exclude_reason"] == "xuxiang_variety"

    shaanxi = full_df.loc[full_df["raw_title"] == "正宗陕西绿心猕猴桃香甜"].iloc[0]
    assert shaanxi["exclude_reason"] == "other_origin"

    seedling = full_df.loc[
        full_df["raw_title"] == "奇异耐寒绿心南北方嫁接 博山爬藤一号果苗猕猴桃"
    ].iloc[0]
    assert seedling["is_seed_or_growing_material"] == 1
    assert seedling["exclude_reason"] == "seed_or_growing_material"

    seedling_male = full_df.loc[full_df["raw_title"] == "绿魁软枣猕猴桃苗公"].iloc[0]
    assert seedling_male["is_seed_or_growing_material"] == 1
    assert seedling_male["exclude_reason"] == "seed_or_growing_material"

    no_geo = full_df.loc[full_df["raw_title"] == "【甜爆了】 正宗绿心猕猴"].iloc[0]
    assert no_geo["exclude_reason"] == "missing_required_geo_keyword"

    promo = full_df.loc[full_df["raw_title"] == "【甜爆了】 夏日优惠"].iloc[0]
    assert promo["is_ocr_noise_or_promo_only"] == 1
    assert promo["exclude_reason"] == "ocr_noise_or_promo_only"

    assert set(exclusion_df["exclude_reason"]) == {
        "duplicate",
        "missing_required_geo_keyword",
        "ocr_noise_or_promo_only",
        "other_origin",
        "seed_or_growing_material",
        "xuxiang_variety",
    }

    with (tmp_path / "pinduoduo_cleaned_full.csv").open(encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle))
    assert "has_xuxiang" in header
    assert "has_biyu" in header
    assert "is_ocr_noise_or_promo_only" in header


def test_build_clean_outputs_keeps_missing_price_relevant_rows_without_title_only_merge(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                screen_index=1,
                card_index=1,
                raw_title="博山碧玉绿心猕猴桃当季",
                raw_price_text="",
                capture_time="2026-04-17T19:34:19+08:00",
            ),
            _base_row(
                screen_index=2,
                card_index=1,
                raw_title="博山碧玉绿心猕猴桃当季",
                raw_price_text="￥199",
                capture_time="2026-04-17T19:35:19+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    missing_price_row = analysis_df.loc[analysis_df["normalized_price"] == "missing_price"].iloc[0]
    priced_row = analysis_df.loc[analysis_df["normalized_price"] == "199"].iloc[0]

    assert pd.isna(missing_price_row["price_value"])
    assert missing_price_row["dedupe_key"] == "博山碧玉绿心猕猴桃当季||missing_price"
    assert priced_row["dedupe_key"] == "博山碧玉绿心猕猴桃当季||199"
    assert len(analysis_df) == 2
    assert exclusion_df.empty
    assert full_df["dedupe_key"].nunique() == 2
