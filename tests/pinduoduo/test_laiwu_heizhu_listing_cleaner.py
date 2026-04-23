from __future__ import annotations

import csv
import importlib
from pathlib import Path

import pandas as pd
import pytest


def _core_module():
    return importlib.import_module("scripts.pinduoduo.02_clean_laiwu_heizhu_listings_core")


def _base_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "brand_slug": "laiwu_heizhu",
        "platform": "pinduoduo",
        "search_keyword": "莱芜黑猪",
        "session_id": "20260416_224914_laiwu_heizhu",
        "screen_index": 1,
        "card_index": 1,
        "raw_title": "得利斯莱芜黑猪去皮五花肉生鲜",
        "raw_price_text": "¥59.2",
        "raw_heat_text": "100人下单",
        "raw_service_text": "坏了包赔",
        "source_text": "title",
        "title_bounds": "[0,0][100,100]",
        "card_bounds": "[0,0][100,100]",
        "screenshot_path": "screens/0001/screen.png",
        "xml_path": "screens/0001/window.xml",
        "ocr_path": "",
        "capture_time": "2026-04-16T22:49:14+08:00",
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

    assert clean_text("  山东  莱芜\n黑猪\t") == "山东 莱芜 黑猪"
    assert clean_text(None) == ""
    assert normalize_title("【山东】 莱芜（黑猪）") == "山东莱芜黑猪"
    assert parse_price("券后 ¥59.2") == pytest.approx(59.2)
    assert parse_price("限1件¥274") == pytest.approx(274.0)
    assert parse_price("包邮") is None


def test_write_csv_strict_uses_utf8_sig(tmp_path):
    write_csv_strict = _core_module().write_csv_strict

    path = tmp_path / "out.csv"
    write_csv_strict(pd.DataFrame([{"a": 1, "b": "莱芜黑猪"}]), path)

    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [{"a": "1", "b": "莱芜黑猪"}]


def test_build_clean_outputs_filters_dedupes_and_writes_outputs(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                session_id="20260416_224914_laiwu_heizhu",
                screen_index=1,
                card_index=1,
                raw_title="得利斯莱芜黑猪去皮五花肉生鲜",
                raw_price_text="¥59.2",
                raw_heat_text="100人下单",
                raw_service_text="坏了包赔",
                capture_time="2026-04-16T22:49:14+08:00",
            ),
            _base_row(
                session_id="20260416_224914_laiwu_heizhu",
                screen_index=2,
                card_index=1,
                raw_title="得利斯莱芜黑猪去皮五花肉生鲜",
                raw_price_text="¥59.2",
                raw_heat_text="",
                raw_service_text="",
                capture_time="2026-04-16T22:50:14+08:00",
            ),
            _base_row(
                screen_index=3,
                card_index=1,
                raw_title="莱芜黑山猪肉礼盒598型",
                raw_price_text="¥274",
                capture_time="2026-04-16T22:51:14+08:00",
            ),
            _base_row(
                screen_index=4,
                card_index=1,
                raw_title="正宗山东莱芜香肠口镇风干五香肠",
                raw_price_text="¥7.35",
                capture_time="2026-04-16T22:52:14+08:00",
            ),
            _base_row(
                screen_index=5,
                card_index=1,
                raw_title="山东特产风干香肠",
                raw_price_text="¥30.5",
                capture_time="2026-04-16T22:53:14+08:00",
            ),
            _base_row(
                screen_index=6,
                card_index=1,
                raw_title="正宗山东莱芜口镇方火烧开袋即食",
                raw_price_text="¥9.5",
                capture_time="2026-04-16T22:54:14+08:00",
            ),
            _base_row(
                screen_index=7,
                card_index=1,
                raw_title="顺丰陕西正宗土黑猪窑洞黑猪肉生鲜肉",
                raw_price_text="¥57",
                capture_time="2026-04-16T22:55:14+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    assert (tmp_path / "pinduoduo_cleaned_full.csv").exists()
    assert (tmp_path / "pinduoduo_analysis_sample.csv").exists()
    assert (tmp_path / "pinduoduo_exclusion_sample.csv").exists()

    assert len(full_df) == 7
    assert set(analysis_df["raw_title"]) == {
        "得利斯莱芜黑猪去皮五花肉生鲜",
        "莱芜黑山猪肉礼盒598型",
        "正宗山东莱芜香肠口镇风干五香肠",
        "山东特产风干香肠",
    }

    kept = analysis_df.loc[analysis_df["raw_title"] == "得利斯莱芜黑猪去皮五花肉生鲜"].iloc[0]
    assert kept["price_value"] == pytest.approx(59.2)
    assert kept["normalized_price"] == "59.2"
    assert kept["dedupe_key"] == "得利斯莱芜黑猪去皮五花肉生鲜||59.2"
    assert kept["duplicate_count"] == 2
    assert kept["is_duplicate_kept"] == 1
    assert kept["is_relevant_title"] == 1
    assert kept["has_laiwu"] == 1
    assert kept["has_heizhu"] == 1
    assert kept["has_required_geo"] == 1
    assert kept["has_required_product"] == 1

    duplicate = full_df.loc[
        (full_df["raw_title"] == "得利斯莱芜黑猪去皮五花肉生鲜") & full_df["dedupe_rank"].eq(2)
    ].iloc[0]
    assert duplicate["exclude_reason"] == "duplicate"
    assert duplicate["is_duplicate_kept"] == 0

    heishanzhu = analysis_df.loc[analysis_df["raw_title"] == "莱芜黑山猪肉礼盒598型"].iloc[0]
    assert heishanzhu["has_heishanzhu"] == 1
    assert heishanzhu["has_pork_product"] == 1

    shandong_sausage = analysis_df.loc[analysis_df["raw_title"] == "山东特产风干香肠"].iloc[0]
    assert shandong_sausage["has_shandong"] == 1
    assert shandong_sausage["has_sausage"] == 1
    assert shandong_sausage["is_relevant_title"] == 1

    no_product = full_df.loc[full_df["raw_title"] == "正宗山东莱芜口镇方火烧开袋即食"].iloc[0]
    assert no_product["exclude_reason"] == "missing_required_product_keyword"

    no_geo = full_df.loc[full_df["raw_title"] == "顺丰陕西正宗土黑猪窑洞黑猪肉生鲜肉"].iloc[0]
    assert no_geo["exclude_reason"] == "missing_required_geo_keyword"

    assert set(exclusion_df["exclude_reason"]) == {
        "duplicate",
        "missing_required_geo_keyword",
        "missing_required_product_keyword",
    }


def test_build_clean_outputs_keeps_missing_price_relevant_rows_without_title_only_merge(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                screen_index=1,
                card_index=1,
                raw_title="莱芜黑猪梅花肉生鲜冷冻",
                raw_price_text="",
                raw_heat_text="100人下单",
                raw_service_text="",
                capture_time="2026-04-16T23:00:00+08:00",
            ),
            _base_row(
                screen_index=2,
                card_index=1,
                raw_title="莱芜黑猪梅花肉生鲜冷冻",
                raw_price_text="券后 ¥58.3",
                raw_heat_text="100人下单",
                raw_service_text="",
                capture_time="2026-04-16T23:01:00+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    missing_price_row = analysis_df.loc[analysis_df["normalized_price"] == "missing_price"].iloc[0]
    priced_row = analysis_df.loc[analysis_df["normalized_price"] == "58.3"].iloc[0]

    assert pd.isna(missing_price_row["price_value"])
    assert missing_price_row["dedupe_key"] == "莱芜黑猪梅花肉生鲜冷冻||missing_price"
    assert priced_row["dedupe_key"] == "莱芜黑猪梅花肉生鲜冷冻||58.3"
    assert len(analysis_df) == 2
    assert exclusion_df.empty
    assert full_df["dedupe_key"].nunique() == 2
