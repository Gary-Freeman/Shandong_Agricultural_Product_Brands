from __future__ import annotations

import importlib
from pathlib import Path

import pandas as pd


core = importlib.import_module("scripts.pinduoduo.02_clean_yicheng_shiliu_listings_core")


def make_row(title: str, price: str = "¥ 19.9", screen_index: int = 1, card_index: int = 1) -> dict[str, object]:
    return {
        "brand_slug": "yicheng_shiliu",
        "platform": "pinduoduo",
        "search_keyword": "山东 枣庄 峄城 石榴",
        "session_id": "test_session",
        "screen_index": screen_index,
        "card_index": card_index,
        "raw_title": title,
        "raw_price_text": price,
        "raw_heat_text": "",
        "raw_service_text": "",
        "source_text": title,
        "title_bounds": "",
        "card_bounds": "",
        "screenshot_path": "",
        "xml_path": "",
        "ocr_path": "",
        "capture_time": "2026-04-18T00:00:00+08:00",
        "parser_version": "test",
        "notes": "",
    }


def test_meiguolai_is_strong_local_product_signal(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("美果来石榴汁 石榴果蔬汁", "¥ 28.8"),
            make_row("枣庄峄城美果来NFC果汁1", "¥ 79.2", screen_index=2),
            make_row("山东枣庄特产美果来【10", "券后 ¥ 113", screen_index=3),
            make_row("美果来石榴小青柠", "¥ 29.9", screen_index=4),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert len(full_df) == 4
    assert exclusion_df.empty
    assert set(analysis_df["raw_title"]) == set(source["raw_title"])
    assert analysis_df["has_meiguolai"].eq(1).all()
    assert analysis_df["has_required_product"].eq(1).all()
    assert analysis_df["has_required_geo"].eq(1).all()


def test_seed_and_growing_materials_are_excluded_even_with_local_terms(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("山东枣庄大马牙石榴树苗盆栽庭院地栽抗冻硬籽甜石榴苗南北方种植", "¥ 27.67"),
            make_row("特大石榴树苗无籽当年结", "券后 ¥ 2.08", screen_index=2),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert analysis_df.empty
    assert set(exclusion_df["exclude_reason"]) == {"seed_or_growing_material"}
    assert full_df["is_seed_or_growing_material"].eq(1).all()


def test_local_processed_products_are_kept_and_classified(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("枣庄特产峄城亚太石榴酒甘呗水滴瓶石榴果酒微醺高颜值", "¥ 20"),
            make_row("石榴汁山东枣庄特产饮料", "¥ 19.77", screen_index=2),
            make_row("【枣庄特产 】石榴岩茶礼", "¥ 58", screen_index=3),
        ]
    )

    _, analysis_df, _ = core.build_clean_outputs(source, output_dir=tmp_path)

    assert set(analysis_df["raw_title"]) == set(source["raw_title"])
    assert analysis_df["is_processed_product"].eq(1).all()
    assert set(analysis_df["product_form"]) == {"wine", "juice", "tea"}


def test_local_tea_and_snack_products_get_specific_product_forms(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("枣庄峄城 新款石榴乌龙茶", "¥ 138"),
            make_row("美果来 石榴煎饼", "¥ 38.5", screen_index=2),
            make_row("枣庄特产 石榴酥肉松蛋卷", "¥ 28.8", screen_index=3),
        ]
    )

    _, analysis_df, _ = core.build_clean_outputs(source, output_dir=tmp_path)

    assert set(analysis_df["raw_title"]) == set(source["raw_title"])
    assert set(analysis_df["product_form"]) == {"tea", "snack"}


def test_other_origin_fresh_fruit_is_excluded(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("陕西临潼软籽甜石榴兵马", "券后 ¥ 14.73"),
            make_row("新疆正宗和田喀什石榴外", "¥ 139", screen_index=2),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert analysis_df.empty
    assert full_df["has_other_origin"].eq(1).all()
    assert set(exclusion_df["exclude_reason"]) == {"other_origin"}


def test_deduplicates_by_normalized_title_and_price(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("枣庄美果来石榴汁", "¥ 116", screen_index=1, card_index=1),
            make_row("枣庄美果来石榴汁", "¥ 116", screen_index=2, card_index=1),
            make_row("枣庄美果来石榴汁", "¥ 58", screen_index=3, card_index=1),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert len(analysis_df) == 2
    duplicate_rows = exclusion_df.loc[exclusion_df["exclude_reason"].eq("duplicate")]
    assert len(duplicate_rows) == 1
    assert full_df.loc[full_df["raw_price_text"].eq("¥ 116"), "duplicate_count"].tolist() == [2, 2]


def test_missing_local_signal_goes_to_review_when_product_related(tmp_path: Path):
    source = pd.DataFrame([make_row("酸甜可口纯石榴汁", "¥ 83.3")])

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)
    review_df = pd.read_csv(tmp_path / "pinduoduo_review_sample.csv", encoding="utf-8-sig")

    assert analysis_df.empty
    assert exclusion_df.iloc[0]["exclude_reason"] == "missing_required_geo_keyword"
    assert full_df.iloc[0]["has_required_product"] == 1
    assert full_df.iloc[0]["has_required_geo"] == 0
    assert review_df.iloc[0]["raw_title"] == "酸甜可口纯石榴汁"
