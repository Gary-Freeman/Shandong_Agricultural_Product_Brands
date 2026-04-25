from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/06_extract_taobao_mobile_comment_ocr.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.taobao_mobile_comment_ocr_cli_module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_session(session_root: Path) -> None:
    session_root.mkdir(parents=True)
    with (session_root / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "session_id": "20260423_taobao_search_filtered_recapture",
            },
            handle,
            ensure_ascii=False,
        )
    with (session_root / "screenshot_manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "sample_group",
                "page_type",
                "capture_index",
                "file_name",
                "relative_path",
                "brand_slug",
                "brand_name",
                "platform",
                "capture_method",
                "source_batch",
                "notes",
            ],
        )
        writer.writeheader()
        writer.writerow(
            {
                "sample_group": "01",
                "page_type": "comment",
                "capture_index": "01",
                "file_name": "01_comment_01.jpg",
                "relative_path": "screenshots/01_comment_01.jpg",
                "brand_slug": "zhangqiu_dacong",
                "brand_name": "章丘大葱",
                "platform": "taobao",
                "capture_method": "manual_screenshot",
                "source_batch": "20260423_taobao_search_filtered_recapture",
                "notes": "",
            }
        )
    screenshots = session_root / "screenshots"
    screenshots.mkdir()
    (screenshots / "01_comment_01.jpg").write_bytes(b"fake-jpg")


def write_detail_csv(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["source_session_id", "sample_group", "screenshot_file", "raw_title", "raw_shop_name"],
        )
        writer.writeheader()
        writer.writerow(
            {
                "source_session_id": "20260423_taobao_search_filtered_recapture",
                "sample_group": "01",
                "screenshot_file": "01_detail_01.jpg",
                "raw_title": "山东章丘大葱新鲜特级现挖",
                "raw_shop_name": "绿参食品专营店",
            }
        )


def test_default_output_dir_sits_under_manual_screenshots_ocr(tmp_path: Path):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"

    assert module.default_output_dir(session_root) == (
        tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture"
    )


def test_default_detail_csv_path_points_to_detail_top_output(tmp_path: Path):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"

    assert module.default_detail_csv_path(session_root) == (
        tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv"
    )


def test_run_extraction_writes_outputs_from_mocked_ocr(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"
    write_session(session_root)
    write_detail_csv(module.default_detail_csv_path(session_root))

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    monkeypatch.setattr(
        module,
        "run_ocr_image",
        lambda engine, image_path: [
            [[[24, 120], [90, 120], [90, 152], [24, 152]], "超赞", 0.99],
            [[[24, 170], [138, 170], [138, 205], [24, 205]], "青禾***", 0.98],
            [[[150, 170], [214, 170], [214, 205], [150, 205]], "88VIP", 0.97],
            [[[24, 230], [548, 230], [548, 312], [24, 312]], "葱很新鲜, 甜脆, 分量足。", 0.98],
            [[[24, 332], [320, 332], [320, 366], [24, 366]], "2026-04-23 规格:5斤装", 0.97],
        ],
    )

    written = module.run_extraction(
        SimpleNamespace(
            session_root=session_root,
            output_dir=None,
            detail_csv=None,
            min_confidence=0.5,
            max_images=None,
            overwrite=False,
        )
    )

    comment_rows = list(csv.DictReader(written.comment_csv.open(encoding="utf-8-sig")))
    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))

    assert comment_rows[0]["detail_title_text"] == "山东章丘大葱新鲜特级现挖"
    assert comment_rows[0]["detail_shop_name"] == "绿参食品专营店"
    assert comment_rows[0]["raw_comment_text"] == "葱很新鲜, 甜脆, 分量足。"
    assert comment_rows[0]["raw_rating_text"] == "超赞"
    assert comment_rows[0]["has_88vip"] == "1"
    assert len(block_rows) == 5
    assert metadata["comment_image_count"] == 1
    assert metadata["comment_row_count"] == 1


def test_run_extraction_keeps_unique_comment_ids_across_multiple_comment_pages(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/laiwu_heizhu/pipelines/taobao/manual_screenshots/01_raw/sessions/20260425_laiwu_heizhu_manual"
    session_root.mkdir(parents=True)
    with (session_root / "metadata.json").open("w", encoding="utf-8") as handle:
        json.dump(
            {
                "brand_slug": "laiwu_heizhu",
                "brand_name": "莱芜黑猪",
                "session_id": "20260425_laiwu_heizhu_manual",
            },
            handle,
            ensure_ascii=False,
        )
    with (session_root / "screenshot_manifest.csv").open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "sample_group",
                "page_type",
                "capture_index",
                "file_name",
                "relative_path",
                "brand_slug",
                "brand_name",
                "platform",
                "capture_method",
                "source_batch",
                "notes",
            ],
        )
        writer.writeheader()
        for file_name, capture_index in (("01_comment_01.jpg", "01"), ("01_comment_02.jpg", "02")):
            writer.writerow(
                {
                    "sample_group": "01",
                    "page_type": "comment",
                    "capture_index": capture_index,
                    "file_name": file_name,
                    "relative_path": f"screenshots/{file_name}",
                    "brand_slug": "laiwu_heizhu",
                    "brand_name": "莱芜黑猪",
                    "platform": "taobao",
                    "capture_method": "manual_screenshot",
                    "source_batch": "20260425_laiwu_heizhu_manual",
                    "notes": "",
                }
            )
    screenshots = session_root / "screenshots"
    screenshots.mkdir()
    (screenshots / "01_comment_01.jpg").write_bytes(b"fake-jpg")
    (screenshots / "01_comment_02.jpg").write_bytes(b"fake-jpg")
    write_detail_csv(module.default_detail_csv_path(session_root))

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    ocr_by_name = {
        "01_comment_01.jpg": [
            [[[24, 120], [90, 120], [90, 152], [24, 152]], "超赞", 0.99],
            [[[24, 170], [138, 170], [138, 205], [24, 205]], "青禾***", 0.98],
            [[[24, 230], [548, 230], [548, 312], [24, 312]], "第一条评论很好吃。", 0.98],
            [[[24, 332], [320, 332], [320, 366], [24, 366]], "2026-04-23 规格:5斤装", 0.97],
        ],
        "01_comment_02.jpg": [
            [[[24, 120], [90, 120], [90, 152], [24, 152]], "超赞", 0.99],
            [[[24, 170], [138, 170], [138, 205], [24, 205]], "松风***", 0.98],
            [[[24, 230], [548, 230], [548, 312], [24, 312]], "第二条评论也很好吃。", 0.98],
            [[[24, 332], [320, 332], [320, 366], [24, 366]], "2026-04-24 规格:5斤装", 0.97],
        ],
    }
    monkeypatch.setattr(module, "run_ocr_image", lambda engine, image_path: ocr_by_name[image_path.name])

    written = module.run_extraction(
        SimpleNamespace(
            session_root=session_root,
            output_dir=None,
            detail_csv=None,
            min_confidence=0.5,
            max_images=None,
            overwrite=False,
        )
    )

    comment_rows = list(csv.DictReader(written.comment_csv.open(encoding="utf-8-sig")))

    assert len(comment_rows) == 2
    assert [row["comment_index"] for row in comment_rows] == ["1", "2"]
    assert [row["comment_id"] for row in comment_rows] == [
        "laiwu_heizhu_taobao_comment_01_0001",
        "laiwu_heizhu_taobao_comment_01_0002",
    ]
    assert [row["comment_screenshot_file"] for row in comment_rows] == ["01_comment_01.jpg", "01_comment_02.jpg"]
