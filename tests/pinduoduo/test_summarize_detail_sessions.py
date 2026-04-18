from __future__ import annotations

import importlib
from pathlib import Path

import pandas as pd


core = importlib.import_module("scripts.pinduoduo.07_summarize_detail_sessions_core")


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")


def write_nodes(path: Path, texts: list[str]) -> None:
    rows = [
        {
            "text": text,
            "class_name": "android.widget.TextView",
            "resource_id": "",
            "bounds": f"[0,{index * 60}][500,{index * 60 + 50}]",
            "left": 0,
            "top": index * 60,
            "right": 500,
            "bottom": index * 60 + 50,
            "center_x": 250,
        }
        for index, text in enumerate(texts, start=1)
    ]
    write_csv(path, rows)


def test_summarize_detail_session_merges_multiscreen_evidence(tmp_path):
    details_root = tmp_path / "data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw"
    session_id = "20260418_124603_tengzhou_malingshu_detail"
    target_id = "tengzhou_malingshu_pdd_analysis_000011"
    session_root = details_root / "sessions" / session_id

    write_csv(
        details_root / "pinduoduo_detail_raw.csv",
        [
            {
                "target_id": target_id,
                "brand_slug": "tengzhou_malingshu",
                "platform": "pinduoduo",
                "detail_session_id": session_id,
                "capture_index": capture_index,
                "capture_time": "2026-04-18T12:46:00+08:00",
                "detail_title": "",
                "detail_price_text": "",
                "detail_seller_text": "",
                "detail_origin_text": "",
                "detail_sales_text": "",
                "detail_service_text": "",
                "detail_spec_text": "",
                "detail_comment_summary_text": "",
                "detail_all_text": "",
                "source_text_node_count": "",
                "screenshot_path": "",
                "xml_path": "",
                "ui_text_nodes_path": "",
                "parser_version": "pdd_detail_manual_v1",
                "notes": "",
            }
            for capture_index in [1, 2, 3]
        ],
    )
    for capture_index in [1, 2, 3]:
        capture_dir = session_root / "captures" / f"{capture_index:04d}"
        capture_dir.mkdir(parents=True, exist_ok=True)
        (capture_dir / "screen.png").write_bytes(b"png")
        (capture_dir / "window.xml").write_text("<hierarchy />", encoding="utf-8")

    write_nodes(
        session_root / "captures/0001/ui_text_nodes.csv",
        [
            "5.2\u6298",
            "\u00a5",
            "5.72",
            "\u5df2\u62fc2962\u65a4",
            "\u8fd9\u4e9b\u4eba\u5df2\u62fc\uff0c\u53c2\u4e0e\u53ef\u76f4\u63a5\u6210\u56e2",
            "# \u5df2\u62fc2962\u65a4\uff0c\u53c2\u4e0e\u7acb\u5373\u62fc\u6210",
            "\u6ed5\u5dde\u9ec4\u76ae\u571f\u8c46\u84b8\u716e\u70e4\u7096\u5403\u4e2a\u5934\u6b63\u597d\u6d0b\u828b\u9a6c\u94c3\u85af\u5f53\u5b63\u852c\u83dc\u975e\u8f6c",
            "\u57fa\u56e0",
            "1271\u4eba\u8bf4\u8be5\u5e97\u201c\u7269\u6d41\u5f88\u5feb\u201d",
        ],
    )
    write_nodes(
        session_root / "captures/0002/ui_text_nodes.csv",
        [
            "\u5546\u54c1\u8bc4\u4ef7(894)",
            "\u7cbe\u9009\u6652\u56fe(18)",
            "\u5e97\u94fa",
            "\u4e00\u5e06\u98ce\u987a\u98df\u54c1\u94fa",
            "\u672c\u5e97\u5df2\u62fc15.3\u4e07+\u4ef6",
            "\u7d2f\u8ba114.6\u4e07\u6761\u597d\u8bc4",
        ],
    )
    write_nodes(
        session_root / "captures/0003/ui_text_nodes.csv",
        [
            "\u5546\u54c1\u8be6\u60c5",
            "\u4ea7\u5730",
            "\u4e2d\u56fd\u5927\u9646/\u5c71\u4e1c\u7701/\u67a3\u5e84\u5e02",
            "\u662f\u5426\u4e3a\u6709\u673a\u98df\u54c1",
            "\u5426",
            "\u5305\u88c5\u65b9\u5f0f",
            "\u6563\u88c5",
        ],
    )

    output_path = tmp_path / "summary.csv"
    result = core.summarize_detail_sessions(
        brand_slug="tengzhou_malingshu",
        details_raw_dir=details_root,
        output_path=output_path,
    )

    assert result == output_path
    summary = pd.read_csv(output_path, encoding="utf-8-sig", keep_default_na=False, dtype=str)
    assert list(summary.columns) == core.SUMMARY_COLUMNS
    assert len(summary) == 1
    row = summary.iloc[0].to_dict()
    assert row["target_id"] == target_id
    assert row["detail_session_id"] == session_id
    assert row["capture_count"] == "3"
    assert row["xml_success_count"] == "3"
    assert row["screenshot_count"] == "3"
    assert row["merged_title"] == "\u6ed5\u5dde\u9ec4\u76ae\u571f\u8c46\u84b8\u716e\u70e4\u7096\u5403\u4e2a\u5934\u6b63\u597d\u6d0b\u828b\u9a6c\u94c3\u85af\u5f53\u5b63\u852c\u83dc\u975e\u8f6c\u57fa\u56e0"
    assert row["price_text"] == "\u00a5 5.72"
    assert row["seller_text"] == "\u4e00\u5e06\u98ce\u987a\u98df\u54c1\u94fa"
    assert row["sales_text"] == "\u5df2\u62fc2962\u65a4 | \u672c\u5e97\u5df2\u62fc15.3\u4e07+\u4ef6"
    assert row["review_count_text"] == "\u5546\u54c1\u8bc4\u4ef7(894)"
    assert row["photo_review_text"] == "\u7cbe\u9009\u6652\u56fe(18)"
    assert row["origin_text"] == "\u4e2d\u56fd\u5927\u9646/\u5c71\u4e1c\u7701/\u67a3\u5e84\u5e02"
    assert row["origin_evidence_source"] == "xml_full_text"
    assert row["origin_evidence_screen"] == "0003"
    assert row["has_local_origin_evidence"] == "1"
    assert row["verification_status"] == "keep_verified"
    assert "\u622a\u56fe\u5b57\u6bb5\u53ef\u80fd\u7701\u7565" in row["verification_notes"]


def test_default_paths_follow_detail_pipeline_layout(tmp_path):
    cli = importlib.import_module("scripts.pinduoduo.07_summarize_detail_sessions")

    assert cli.default_details_raw_dir(tmp_path, "tengzhou_malingshu") == (
        tmp_path / "data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw"
    )
    assert cli.default_output_path(tmp_path, "tengzhou_malingshu") == (
        tmp_path / "data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/02_extract/pinduoduo_detail_session_summary.csv"
    )
