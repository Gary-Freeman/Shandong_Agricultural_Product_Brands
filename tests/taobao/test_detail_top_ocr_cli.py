from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.detail_top_ocr_cli_module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write_manifest(session_root: Path) -> None:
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
                "page_type": "detail",
                "capture_index": "01",
                "file_name": "01_detail_01.jpg",
                "relative_path": "screenshots/01_detail_01.jpg",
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
    (screenshots / "01_detail_01.jpg").write_bytes(b"fake-jpg")


def test_default_output_dir_sits_under_manual_screenshots_ocr(tmp_path: Path):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"

    assert module.default_output_dir(session_root) == (
        tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture"
    )


def test_run_extraction_writes_outputs_from_mocked_ocr(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"
    write_manifest(session_root)

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    monkeypatch.setattr(
        module,
        "run_ocr_image",
        lambda engine, image_path: [
            [[[20, 875], [80, 875], [80, 910], [20, 910]], "天猫", 0.99],
            [[[20, 920], [220, 920], [220, 970], [20, 970]], "券后￥28.47", 0.99],
            [[[20, 990], [710, 990], [710, 1060], [20, 1060]], "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97],
            [[[20, 1430], [210, 1430], [210, 1470], [20, 1470]], "1斤 特级去皮...", 0.94],
            [[[610, 1430], [710, 1430], [710, 1470], [610, 1470]], "共5款", 0.94],
            [[[20, 1650], [260, 1650], [260, 1690], [20, 1690]], "绿参食品专营店", 0.96],
            [[[280, 1650], [430, 1650], [430, 1690], [280, 1690]], "36.8万粉丝", 0.96],
            [[[20, 1710], [210, 1710], [210, 1750], [20, 1750]], "宝贝质量 4.6 中", 0.96],
            [[[20, 1780], [220, 1780], [220, 1820], [20, 1820]], "评价·6000+", 0.99],
        ],
    )

    written = module.run_extraction(
        SimpleNamespace(
            session_root=session_root,
            output_dir=None,
            min_confidence=0.5,
            max_images=None,
            overwrite=False,
        )
    )

    detail_rows = list(csv.DictReader(written.detail_csv.open(encoding="utf-8-sig")))
    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))

    assert detail_rows[0]["raw_price_text"] == "券后￥28.47"
    assert detail_rows[0]["raw_shop_platform_badge"] == "天猫"
    assert detail_rows[0]["raw_title"] == "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头"
    assert detail_rows[0]["raw_sku_options_text"] == "1斤 特级去皮..."
    assert detail_rows[0]["raw_sku_option_count_text"] == "共5款"
    assert detail_rows[0]["raw_shop_name"] == "绿参食品专营店"
    assert detail_rows[0]["raw_shop_fans_text"] == "36.8万粉丝"
    assert detail_rows[0]["raw_shop_product_quality_text"] == "宝贝质量 4.6 中"
    assert "评价·6000+" not in detail_rows[0]["top_source_text"]
    assert len(block_rows) == 9
    assert metadata["detail_image_count"] == 1
