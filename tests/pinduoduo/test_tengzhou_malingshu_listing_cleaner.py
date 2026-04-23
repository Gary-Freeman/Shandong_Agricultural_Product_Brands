from __future__ import annotations

import importlib
from pathlib import Path

import pandas as pd


core = importlib.import_module("scripts.pinduoduo.02_clean_tengzhou_malingshu_listings_core")


def make_row(title: str, price: str = "¥ 10.01", screen_index: int = 1, card_index: int = 1) -> dict[str, object]:
    return {
        "brand_slug": "tengzhou_malingshu",
        "platform": "pinduoduo",
        "search_keyword": "山东 枣庄 滕州 马铃薯",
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
        "capture_time": "2026-04-18T01:00:00+08:00",
        "parser_version": "test",
        "notes": "",
    }


def test_tudou_and_malingshu_with_tengzhou_or_zaozhuang_are_kept(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("滕州黄皮土豆蒸煮烤炖吃", "券后 ¥ 10.01"),
            make_row("山东滕州农家小土豆马铃", "¥ 10.9", screen_index=2),
            make_row("滕州特产马铃薯土豆迷你", "¥ 19.9", screen_index=3),
            make_row("枣庄滕州黄皮黄心土豆洋芋", "¥ 19", screen_index=4),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert len(full_df) == 4
    assert exclusion_df.empty
    assert set(analysis_df["raw_title"]) == set(source["raw_title"])
    assert analysis_df["has_required_product"].eq(1).all()
    assert analysis_df["has_required_local_geo"].eq(1).all()
    assert set(analysis_df["origin_confidence"]) == {"title_strong"}


def test_shandong_potato_without_tengzhou_or_zaozhuang_goes_to_review(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("山东现挖小土豆新鲜黄皮", "券后 ¥ 8.6"),
            make_row("山东土豆黄皮黄心批发价", "¥ 3.66", screen_index=2),
            make_row("新土豆山东新鲜现挖黄皮", "¥ 13.56", screen_index=3),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)
    review_df = pd.read_csv(tmp_path / "pinduoduo_review_sample.csv", encoding="utf-8-sig")

    assert analysis_df.empty
    assert set(exclusion_df["exclude_reason"]) == {"missing_required_local_geo_keyword"}
    assert full_df["origin_confidence"].eq("review_needed").all()
    assert set(review_df["raw_title"]) == set(source["raw_title"])


def test_truncated_tengzhou_fresh_titles_go_to_review(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("山东滕州正宗新鲜", "¥ 9.5"),
            make_row("2026山东滕州直发沙地精", "¥ 18.8", screen_index=2),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)
    review_df = pd.read_csv(tmp_path / "pinduoduo_review_sample.csv", encoding="utf-8-sig")

    assert analysis_df.empty
    assert full_df["is_title_truncated"].eq(1).all()
    assert set(exclusion_df["exclude_reason"]) == {"title_too_short_or_truncated"}
    assert set(review_df["raw_title"]) == set(source["raw_title"])


def test_prepared_potato_foods_are_kept_when_local(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("滕州土豆丝香辣即食下饭菜", "¥ 9.9"),
            make_row("枣庄滕州土豆片薯片零食", "¥ 12.8", screen_index=2),
            make_row("山东滕州土豆粉火锅粉条", "¥ 8.8", screen_index=3),
        ]
    )

    _, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert exclusion_df.empty
    assert set(analysis_df["raw_title"]) == set(source["raw_title"])
    assert analysis_df["is_processed_or_prepared_food"].eq(1).all()
    assert set(analysis_df["product_form"]) == {"prepared"}


def test_sams_title_is_not_excluded_as_other_origin(tmp_path: Path):
    source = pd.DataFrame([make_row("山姆超市新鲜种植黄心新", "券后 ¥ 27.99")])

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)
    review_df = pd.read_csv(tmp_path / "pinduoduo_review_sample.csv", encoding="utf-8-sig")

    assert analysis_df.empty
    assert full_df.iloc[0]["has_other_origin"] == 0
    assert exclusion_df.iloc[0]["exclude_reason"] == "title_too_short_or_truncated"
    assert review_df.iloc[0]["raw_title"] == "山姆超市新鲜种植黄心新"


def test_unrelated_local_specialties_and_other_origins_are_excluded(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("山东枣庄老面烧饼特产传", "¥ 6.47"),
            make_row("山东枣庄辣子鸡特产滕州", "¥ 18", screen_index=2),
            make_row("山东潍坊土豆 新鲜黄心马", "¥ 7.82", screen_index=3),
            make_row("徐州丰沛县特产老粥大豆", "券后 ¥ 6.2", screen_index=4),
        ]
    )

    _, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert analysis_df.empty
    reasons = dict(zip(exclusion_df["raw_title"], exclusion_df["exclude_reason"]))
    assert reasons["山东枣庄老面烧饼特产传"] == "noise_or_unrelated_product"
    assert reasons["山东枣庄辣子鸡特产滕州"] == "noise_or_unrelated_product"
    assert reasons["山东潍坊土豆 新鲜黄心马"] == "other_origin"
    assert reasons["徐州丰沛县特产老粥大豆"] == "other_origin"


def test_truncated_unrelated_local_specialties_do_not_enter_review(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("山东特产枣庄老式老面烧", "¥ 11.7"),
            make_row("山东农家糊涂面枣庄食用", "¥ 4.75", screen_index=2),
            make_row("山东特产枣庄挎包", "¥ 14.39", screen_index=3),
        ]
    )

    _, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)
    review_df = pd.read_csv(tmp_path / "pinduoduo_review_sample.csv", encoding="utf-8-sig")

    assert analysis_df.empty
    assert review_df.empty
    assert set(exclusion_df["exclude_reason"]) == {"noise_or_unrelated_product"}


def test_seed_potatoes_are_excluded(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("滕州马铃薯种薯土豆种子", "¥ 5.8"),
            make_row("山东滕州土豆种植用原种", "¥ 9.9", screen_index=2),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert analysis_df.empty
    assert full_df["is_seed_or_growing_material"].eq(1).all()
    assert set(exclusion_df["exclude_reason"]) == {"seed_or_growing_material"}


def test_deduplicates_by_normalized_title_and_price(tmp_path: Path):
    source = pd.DataFrame(
        [
            make_row("滕州黄皮土豆蒸煮烤炖吃", "券后 ¥ 10.01", screen_index=1, card_index=1),
            make_row("滕州黄皮土豆蒸煮烤炖吃", "券后 ¥ 10.01", screen_index=2, card_index=1),
            make_row("滕州黄皮土豆蒸煮烤炖吃", "¥ 5.01", screen_index=3, card_index=1),
        ]
    )

    full_df, analysis_df, exclusion_df = core.build_clean_outputs(source, output_dir=tmp_path)

    assert len(analysis_df) == 2
    duplicate_rows = exclusion_df.loc[exclusion_df["exclude_reason"].eq("duplicate")]
    assert len(duplicate_rows) == 1
    assert full_df.loc[full_df["raw_price_text"].eq("券后 ¥ 10.01"), "duplicate_count"].tolist() == [2, 2]
