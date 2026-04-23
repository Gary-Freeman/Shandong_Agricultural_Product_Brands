from __future__ import annotations

import csv
import importlib
from pathlib import Path

import pandas as pd
import pytest


def _core_module():
    return importlib.import_module("scripts.pinduoduo.02_clean_huangdao_lanmei_listings_core")


def _base_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "brand_slug": "huangdao_lanmei",
        "platform": "pinduoduo",
        "search_keyword": "山东 青岛 黄岛 蓝莓",
        "session_id": "20260417_104548_huangdao_lanmei",
        "screen_index": 1,
        "card_index": 1,
        "raw_title": "山东青岛蓝莓当季鲜果颗大果粉足酸甜",
        "raw_price_text": "券后 ¥29.9",
        "raw_heat_text": "100人下单",
        "raw_service_text": "坏果包赔",
        "source_text": "title",
        "title_bounds": "[0,0][100,100]",
        "card_bounds": "[0,0][100,100]",
        "screenshot_path": "screens/0001/screen.png",
        "xml_path": "screens/0001/window.xml",
        "ocr_path": "",
        "capture_time": "2026-04-17T10:45:48+08:00",
        "parser_version": "1.0",
        "notes": "",
    }
    row.update(overrides)
    return row


def test_clean_text_normalize_title_and_parse_price():
    core = _core_module()
    clean_text = core.clean_text
    normalize_title = core.normalize_title
    parse_price = core.parse_price

    assert clean_text("  山东  青岛\n蓝莓\t") == "山东 青岛 蓝莓"
    assert clean_text(None) == ""
    assert normalize_title("【山东青岛】蓝莓（果酱）") == "山东青岛蓝莓果酱"
    assert parse_price("券后 ¥29.9") == pytest.approx(29.9)
    assert parse_price("限2件 36") == pytest.approx(36.0)
    assert parse_price("包邮") is None


def test_write_csv_strict_uses_utf8_sig(tmp_path):
    write_csv_strict = _core_module().write_csv_strict

    path = tmp_path / "out.csv"
    write_csv_strict(pd.DataFrame([{"a": 1, "b": "山东青岛蓝莓"}]), path)

    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [{"a": "1", "b": "山东青岛蓝莓"}]


def test_build_clean_outputs_filters_dedupes_and_keeps_processed_products(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                session_id="20260417_104548_huangdao_lanmei",
                screen_index=1,
                card_index=1,
                raw_title="山东青岛蓝莓当季鲜果颗大果粉足酸甜",
                raw_price_text="券后 ¥29.9",
                raw_heat_text="100人下单",
                raw_service_text="坏果包赔",
                capture_time="2026-04-17T10:45:48+08:00",
            ),
            _base_row(
                session_id="20260417_104548_huangdao_lanmei",
                screen_index=2,
                card_index=1,
                raw_title="山东青岛蓝莓当季鲜果颗大果粉足酸甜",
                raw_price_text="券后 ¥29.9",
                raw_heat_text="",
                raw_service_text="",
                capture_time="2026-04-17T10:46:48+08:00",
            ),
            _base_row(
                screen_index=3,
                card_index=1,
                raw_title="黄岛蓝莓果酱无添加早餐面包涂抹酱",
                raw_price_text="¥18.8",
                capture_time="2026-04-17T10:47:48+08:00",
            ),
            _base_row(
                screen_index=4,
                card_index=1,
                raw_title="山东蓝莓干独立包装酸甜零食",
                raw_price_text="¥15.5",
                capture_time="2026-04-17T10:48:48+08:00",
            ),
            _base_row(
                screen_index=5,
                card_index=1,
                raw_title="青岛蓝莓原浆果汁饮料125ml",
                raw_price_text="¥21.98",
                capture_time="2026-04-17T10:49:48+08:00",
            ),
            _base_row(
                screen_index=6,
                card_index=1,
                raw_title="山东青岛蓝莓苗果树当年结果盆栽",
                raw_price_text="¥16.4",
                capture_time="2026-04-17T10:50:48+08:00",
            ),
            _base_row(
                screen_index=7,
                card_index=1,
                raw_title="云南蓝莓新鲜水果当季鲜果",
                raw_price_text="¥19.9",
                capture_time="2026-04-17T10:51:48+08:00",
            ),
            _base_row(
                screen_index=8,
                card_index=1,
                raw_title="青岛苹果新鲜水果",
                raw_price_text="¥12.0",
                capture_time="2026-04-17T10:52:48+08:00",
            ),
            _base_row(
                screen_index=9,
                card_index=1,
                raw_title="蓝莓鲜果大果顺丰包邮",
                raw_price_text="¥33.0",
                capture_time="2026-04-17T10:53:48+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    assert (tmp_path / "pinduoduo_cleaned_full.csv").exists()
    assert (tmp_path / "pinduoduo_analysis_sample.csv").exists()
    assert (tmp_path / "pinduoduo_exclusion_sample.csv").exists()

    assert len(full_df) == 9
    assert set(analysis_df["raw_title"]) == {
        "山东青岛蓝莓当季鲜果颗大果粉足酸甜",
        "黄岛蓝莓果酱无添加早餐面包涂抹酱",
        "山东蓝莓干独立包装酸甜零食",
        "青岛蓝莓原浆果汁饮料125ml",
    }

    kept = analysis_df.loc[analysis_df["raw_title"] == "山东青岛蓝莓当季鲜果颗大果粉足酸甜"].iloc[0]
    assert kept["price_value"] == pytest.approx(29.9)
    assert kept["normalized_price"] == "29.9"
    assert kept["dedupe_key"] == "山东青岛蓝莓当季鲜果颗大果粉足酸甜||29.9"
    assert kept["duplicate_count"] == 2
    assert kept["is_duplicate_kept"] == 1
    assert kept["is_relevant_title"] == 1
    assert kept["has_lanmei"] == 1
    assert kept["has_qingdao"] == 1
    assert kept["has_shandong"] == 1
    assert kept["has_required_geo"] == 1
    assert kept["is_seed_or_growing_material"] == 0
    assert kept["is_processed_product"] == 0

    duplicate = full_df.loc[
        (full_df["raw_title"] == "山东青岛蓝莓当季鲜果颗大果粉足酸甜") & full_df["dedupe_rank"].eq(2)
    ].iloc[0]
    assert duplicate["exclude_reason"] == "duplicate"
    assert duplicate["is_duplicate_kept"] == 0

    jam = analysis_df.loc[analysis_df["raw_title"] == "黄岛蓝莓果酱无添加早餐面包涂抹酱"].iloc[0]
    assert jam["has_huangdao"] == 1
    assert jam["is_processed_product"] == 1
    assert jam["exclude_reason"] == ""

    dried = analysis_df.loc[analysis_df["raw_title"] == "山东蓝莓干独立包装酸甜零食"].iloc[0]
    assert dried["is_processed_product"] == 1
    assert dried["exclude_reason"] == ""

    drink = analysis_df.loc[analysis_df["raw_title"] == "青岛蓝莓原浆果汁饮料125ml"].iloc[0]
    assert drink["is_processed_product"] == 1
    assert drink["exclude_reason"] == ""

    seed = full_df.loc[full_df["raw_title"] == "山东青岛蓝莓苗果树当年结果盆栽"].iloc[0]
    assert seed["exclude_reason"] == "seed_or_growing_material"

    other_origin = full_df.loc[full_df["raw_title"] == "云南蓝莓新鲜水果当季鲜果"].iloc[0]
    assert other_origin["exclude_reason"] == "other_origin"
    assert other_origin["has_other_origin"] == 1

    no_product = full_df.loc[full_df["raw_title"] == "青岛苹果新鲜水果"].iloc[0]
    assert no_product["exclude_reason"] == "missing_required_product_keyword"

    no_geo = full_df.loc[full_df["raw_title"] == "蓝莓鲜果大果顺丰包邮"].iloc[0]
    assert no_geo["exclude_reason"] == "missing_required_geo_keyword"

    assert set(exclusion_df["exclude_reason"]) == {
        "duplicate",
        "missing_required_geo_keyword",
        "missing_required_product_keyword",
        "other_origin",
        "seed_or_growing_material",
    }

    with (tmp_path / "pinduoduo_cleaned_full.csv").open(encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle))
    assert "is_processed_product" in header
    assert "exclude_reason" in header


def test_build_clean_outputs_keeps_missing_price_relevant_rows_without_title_only_merge(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                screen_index=1,
                card_index=1,
                raw_title="山东青岛蓝莓果汁饮料125ml",
                raw_price_text="",
                raw_heat_text="100人下单",
                raw_service_text="",
                capture_time="2026-04-17T11:00:00+08:00",
            ),
            _base_row(
                screen_index=2,
                card_index=1,
                raw_title="山东青岛蓝莓果汁饮料125ml",
                raw_price_text="券后 ¥21.98",
                raw_heat_text="100人下单",
                raw_service_text="",
                capture_time="2026-04-17T11:01:00+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    missing_price_row = analysis_df.loc[analysis_df["normalized_price"] == "missing_price"].iloc[0]
    priced_row = analysis_df.loc[analysis_df["normalized_price"] == "21.98"].iloc[0]

    assert pd.isna(missing_price_row["price_value"])
    assert missing_price_row["dedupe_key"] == "山东青岛蓝莓果汁饮料125ml||missing_price"
    assert priced_row["dedupe_key"] == "山东青岛蓝莓果汁饮料125ml||21.98"
    assert len(analysis_df) == 2
    assert exclusion_df.empty
    assert full_df["dedupe_key"].nunique() == 2
