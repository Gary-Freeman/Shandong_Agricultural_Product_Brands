from __future__ import annotations

import csv
import importlib
from pathlib import Path

import pandas as pd
import pytest


def _core_module():
    return importlib.import_module("scripts.pinduoduo.02_clean_zhangqiu_dacong_listings_core")


def _base_row(**overrides: object) -> dict[str, object]:
    row: dict[str, object] = {
        "brand_slug": "zhangqiu_dacong",
        "platform": "pinduoduo",
        "search_keyword": "章丘大葱",
        "session_id": "20260416_200253_zhangqiu_dacong",
        "screen_index": 1,
        "card_index": 1,
        "raw_title": "山东章丘大葱新鲜特级",
        "raw_price_text": "券后 ¥5.9",
        "raw_heat_text": "100人下单",
        "raw_service_text": "坏了包赔",
        "source_text": "title",
        "title_bounds": "[0,0][100,100]",
        "card_bounds": "[0,0][100,100]",
        "screenshot_path": "screens/0001/screen.png",
        "xml_path": "screens/0001/window.xml",
        "ocr_path": "",
        "capture_time": "2026-04-16T20:00:00+08:00",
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

    assert clean_text("  山东  章丘\n大葱\t") == "山东 章丘 大葱"
    assert clean_text(None) == ""
    assert normalize_title("【山东】 章丘（大葱）") == "山东章丘大葱"
    assert parse_price("券后 ¥5.9") == pytest.approx(5.9)
    assert parse_price("限1件¥23") == pytest.approx(23.0)
    assert parse_price("包邮") is None


def test_read_csv_auto_supports_utf8_and_gb18030(tmp_path):
    read_csv_auto = _core_module().read_csv_auto

    utf8_path = tmp_path / "utf8.csv"
    utf8_path.write_text("a,b\n1,2\n", encoding="utf-8")
    gb_path = tmp_path / "gb.csv"
    gb_path.write_bytes("标题,价格\n山东大葱,5.9\n".encode("gb18030"))

    utf8_df = read_csv_auto(utf8_path)
    gb_df = read_csv_auto(gb_path)

    assert utf8_df.to_dict(orient="records") == [{"a": 1, "b": 2}]
    assert gb_df.to_dict(orient="records") == [{"标题": "山东大葱", "价格": 5.9}]


def test_write_csv_strict_uses_utf8_sig(tmp_path):
    write_csv_strict = _core_module().write_csv_strict

    path = tmp_path / "out.csv"
    write_csv_strict(pd.DataFrame([{"a": 1, "b": "山东大葱"}]), path)

    raw = path.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert rows == [{"a": "1", "b": "山东大葱"}]


def test_write_csv_strict_reports_permission_error(tmp_path, monkeypatch):
    write_csv_strict = _core_module().write_csv_strict

    path = tmp_path / "locked.csv"

    def fake_open(*args, **kwargs):
        raise PermissionError(13, "Permission denied", str(path))

    monkeypatch.setattr(Path, "open", fake_open)

    with pytest.raises(PermissionError, match="locked by Excel/WPS|locked.csv"):
        write_csv_strict(pd.DataFrame([{"a": 1}]), path)


def test_build_clean_outputs_filters_dedupes_and_writes_outputs(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                session_id="20260416_200253_zhangqiu_dacong",
                screen_index=1,
                card_index=1,
                raw_title="山东章丘大葱新鲜特级",
                raw_price_text="券后 ¥5.9",
                raw_heat_text="100人下单",
                raw_service_text="坏了包赔",
                capture_time="2026-04-16T20:00:00+08:00",
            ),
            _base_row(
                session_id="20260416_203508_zhangqiu_dacong",
                screen_index=3,
                card_index=2,
                raw_title="山东章丘大葱新鲜特级",
                raw_price_text="券后 ¥5.9",
                raw_heat_text="",
                raw_service_text="",
                capture_time="2026-04-16T20:03:00+08:00",
            ),
            _base_row(
                session_id="20260416_200253_zhangqiu_dacong",
                screen_index=2,
                card_index=1,
                raw_title="济南大葱农家直发",
                raw_price_text="",
                raw_heat_text="已拼1000件",
                raw_service_text="",
                capture_time="2026-04-16T20:01:00+08:00",
            ),
            _base_row(
                session_id="20260416_203508_zhangqiu_dacong",
                screen_index=4,
                card_index=1,
                raw_title="铁杆大葱新鲜",
                raw_price_text="¥3.8",
                raw_heat_text="已拼100件",
                raw_service_text="",
                capture_time="2026-04-16T20:04:00+08:00",
            ),
            _base_row(
                session_id="20260416_203508_zhangqiu_dacong",
                screen_index=5,
                card_index=1,
                raw_title="山东大葱种子高产",
                raw_price_text="¥9.9",
                raw_heat_text="",
                raw_service_text="",
                capture_time="2026-04-16T20:05:00+08:00",
            ),
            _base_row(
                session_id="20260416_203508_zhangqiu_dacong",
                screen_index=6,
                card_index=1,
                raw_title="山东白菜新鲜",
                raw_price_text="¥4.0",
                raw_heat_text="",
                raw_service_text="",
                capture_time="2026-04-16T20:06:00+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    assert (tmp_path / "pinduoduo_cleaned_full.csv").exists()
    assert (tmp_path / "pinduoduo_analysis_sample.csv").exists()
    assert (tmp_path / "pinduoduo_exclusion_sample.csv").exists()

    assert len(full_df) == 6
    assert len(analysis_df) == 3
    assert set(analysis_df["raw_title"]) == {
        "山东章丘大葱新鲜特级",
        "济南大葱农家直发",
        "山东大葱种子高产",
    }

    kept = analysis_df.loc[analysis_df["raw_title"] == "山东章丘大葱新鲜特级"].iloc[0]
    assert kept["price_value"] == pytest.approx(5.9)
    assert kept["normalized_price"] == "5.9"
    assert kept["dedupe_key"] == "山东章丘大葱新鲜特级||5.9"
    assert kept["duplicate_count"] == 2
    assert kept["is_duplicate_kept"] == 1
    assert kept["is_relevant_title"] == 1
    assert kept["has_dacong"] == 1
    assert kept["has_shandong"] == 1
    assert kept["has_zhangqiu"] == 1
    assert kept["has_required_geo"] == 1
    assert kept["is_seed_or_growing_material"] == 0

    duplicate = full_df.loc[
        (full_df["raw_title"] == "山东章丘大葱新鲜特级")
        & (full_df["session_id"] == "20260416_203508_zhangqiu_dacong")
    ].iloc[0]
    assert duplicate["exclude_reason"] == "duplicate"
    assert duplicate["is_duplicate_kept"] == 0

    no_geo = full_df.loc[full_df["raw_title"] == "铁杆大葱新鲜"].iloc[0]
    assert no_geo["exclude_reason"] == "missing_required_geo_keyword"
    assert no_geo["is_relevant_title"] == 0

    no_product = full_df.loc[full_df["raw_title"] == "山东白菜新鲜"].iloc[0]
    assert no_product["exclude_reason"] == "missing_required_product_keyword"

    seed = analysis_df.loc[analysis_df["raw_title"] == "山东大葱种子高产"].iloc[0]
    assert seed["is_seed_or_growing_material"] == 1

    assert set(exclusion_df["exclude_reason"]) == {
        "duplicate",
        "missing_required_geo_keyword",
        "missing_required_product_keyword",
    }

    with (tmp_path / "pinduoduo_cleaned_full.csv").open(encoding="utf-8-sig", newline="") as handle:
        header = next(csv.reader(handle))
    assert "dedupe_key" in header
    assert "exclude_reason" in header


def test_build_clean_outputs_keeps_missing_price_relevant_rows_without_title_only_merge(tmp_path):
    build_clean_outputs = _core_module().build_clean_outputs

    raw_df = pd.DataFrame(
        [
            _base_row(
                session_id="20260416_210000_zhangqiu_dacong",
                screen_index=1,
                card_index=1,
                raw_title="山东大葱无价样本",
                raw_price_text="",
                raw_heat_text="100人下单",
                raw_service_text="",
                capture_time="2026-04-16T21:00:00+08:00",
            ),
            _base_row(
                session_id="20260416_210000_zhangqiu_dacong",
                screen_index=2,
                card_index=1,
                raw_title="山东大葱无价样本",
                raw_price_text="券后 ¥6.6",
                raw_heat_text="100人下单",
                raw_service_text="",
                capture_time="2026-04-16T21:01:00+08:00",
            ),
        ]
    )

    full_df, analysis_df, exclusion_df = build_clean_outputs(raw_df, output_dir=tmp_path)

    assert "山东大葱无价样本" in set(analysis_df["raw_title"])
    missing_price_row = analysis_df.loc[analysis_df["normalized_price"] == "missing_price"].iloc[0]
    priced_row = analysis_df.loc[analysis_df["normalized_price"] == "6.6"].iloc[0]

    assert pd.isna(missing_price_row["price_value"])
    assert missing_price_row["normalized_price"] == "missing_price"
    assert missing_price_row["is_duplicate_kept"] == 1
    assert missing_price_row["dedupe_key"] == "山东大葱无价样本||missing_price"
    assert priced_row["dedupe_key"] == "山东大葱无价样本||6.6"
    assert len(analysis_df) == 2
    assert exclusion_df.empty
    assert full_df["dedupe_key"].nunique() == 2
