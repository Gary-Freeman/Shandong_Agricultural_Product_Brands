from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/05_extract_taobao_mobile_detail_ocr.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.taobao_mobile_detail_ocr_cli_module", MODULE_PATH)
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
    Image.new("RGB", (750, 4000), color=(255, 255, 255)).save(screenshots / "01_detail_01.jpg", format="JPEG")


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
    band_results = {
        "01_detail_01_title_price.jpg": [
            [[[20, 875], [80, 875], [80, 910], [20, 910]], "天猫", 0.99],
            [[[20, 920], [220, 920], [220, 970], [20, 970]], "券后￥28.47", 0.99],
            [[[20, 990], [710, 990], [710, 1060], [20, 1060]], "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97],
        ],
        "01_detail_01_service.jpg": [],
        "01_detail_01_sku.jpg": [
            [[[20, 170], [210, 170], [210, 210], [20, 210]], "1斤 特级去皮...", 0.94],
            [[[610, 170], [710, 170], [710, 210], [610, 210]], "共5款", 0.94],
        ],
        "01_detail_01_shop.jpg": [
            [[[20, 0], [260, 0], [260, 40], [20, 40]], "绿参食品专营店", 0.96],
            [[[280, 0], [430, 0], [430, 40], [280, 40]], "36.8万粉丝", 0.96],
            [[[20, 60], [210, 60], [210, 100], [20, 100]], "宝贝质量 4.6 中", 0.96],
            [[[20, 130], [220, 130], [220, 170], [20, 170]], "评价·6000+", 0.99],
        ],
        "01_detail_01_title_focus.jpg": [],
    }
    monkeypatch.setattr(module, "run_ocr_image", lambda engine, image_path: band_results[image_path.name])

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
    title_price_crop = written.detail_csv.parent / "bands" / "01" / "01_detail_01_title_price.jpg"
    title_price_ocr = written.detail_csv.parent / "screens" / "01" / "01_detail_01_title_price.ocr.txt"
    aggregate_ocr = written.detail_csv.parent / "screens" / "01" / "ocr.txt"
    service_ocr = written.detail_csv.parent / "screens" / "01" / "01_detail_01_service.ocr.txt"
    sku_ocr = written.detail_csv.parent / "screens" / "01" / "01_detail_01_sku.ocr.txt"
    shop_ocr = written.detail_csv.parent / "screens" / "01" / "01_detail_01_shop.ocr.txt"

    assert detail_rows[0]["raw_price_text"] == "券后￥28.47"
    assert detail_rows[0]["raw_shop_platform_badge"] == "天猫"
    assert detail_rows[0]["raw_title"] == "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头"
    assert detail_rows[0]["raw_sku_options_text"] == "1斤 特级去皮..."
    assert detail_rows[0]["raw_sku_option_count_text"] == "共5款"
    assert detail_rows[0]["raw_shop_name"] == "绿参食品专营店"
    assert detail_rows[0]["raw_shop_fans_text"] == "36.8万粉丝"
    assert detail_rows[0]["raw_shop_product_quality_text"] == "宝贝质量 4.6 中"
    assert detail_rows[0]["ocr_path"] == "screens/01/ocr.txt"
    assert "评价·6000+" not in detail_rows[0]["top_source_text"]
    assert len(block_rows) == 9
    assert metadata["detail_image_count"] == 1
    assert metadata["top_height"] == 2400
    assert metadata["band_names"] == ["title_price", "service", "sku", "shop"]
    assert title_price_crop.exists()
    assert Image.open(title_price_crop).size == (750, 980)
    assert aggregate_ocr.read_text(encoding="utf-8") == (
        "天猫\n"
        "券后￥28.47\n"
        "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头\n"
        "1斤 特级去皮...\n"
        "共5款\n"
        "绿参食品专营店\n"
        "36.8万粉丝\n"
        "宝贝质量 4.6 中\n"
        "评价·6000+\n"
    )
    assert title_price_ocr.read_text(encoding="utf-8") == "天猫\n券后￥28.47\n山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头\n"
    assert service_ocr.read_text(encoding="utf-8") == ""
    assert sku_ocr.read_text(encoding="utf-8") == "1斤 特级去皮...\n共5款\n"
    assert shop_ocr.read_text(encoding="utf-8") == "绿参食品专营店\n36.8万粉丝\n宝贝质量 4.6 中\n评价·6000+\n"


def test_run_extraction_skips_zero_height_bands_for_short_images(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture"
    write_manifest(session_root)
    Image.new("RGB", (750, 900), color=(255, 255, 255)).save(session_root / "screenshots" / "01_detail_01.jpg", format="JPEG")

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    short_band_results = {
        "01_detail_01_title_price.jpg": [
            [[[20, 120], [220, 120], [220, 170], [20, 170]], "券后￥28.47", 0.99],
            [[[20, 220], [710, 220], [710, 280], [20, 280]], "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头", 0.97],
        ],
        "01_detail_01_service.jpg": [],
    }
    monkeypatch.setattr(
        module,
        "run_ocr_image",
        lambda engine, image_path: short_band_results[image_path.name],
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
    band_dir = written.detail_csv.parent / "bands" / "01"
    screens_dir = written.detail_csv.parent / "screens" / "01"

    assert detail_rows[0]["raw_price_text"] == "券后￥28.47"
    assert detail_rows[0]["ocr_path"] == "screens/01/ocr.txt"
    assert (band_dir / "01_detail_01_title_price.jpg").exists()
    if (band_dir / "01_detail_01_service.jpg").exists():
        assert Image.open(band_dir / "01_detail_01_service.jpg").size[1] > 0
    assert not (band_dir / "01_detail_01_sku.jpg").exists()
    assert not (band_dir / "01_detail_01_shop.jpg").exists()
    if (screens_dir / "01_detail_01_service.ocr.txt").exists():
        assert screens_dir.joinpath("01_detail_01_service.ocr.txt").read_text(encoding="utf-8") == ""
    assert screens_dir.joinpath("ocr.txt").read_text(encoding="utf-8") == (
        "券后￥28.47\n"
        "山东章丘大葱新鲜特级现挖正宗甜脆铁杆大葱特产蔬菜香红葱头\n"
    )


def test_run_extraction_merges_multiple_detail_pages_within_one_group(tmp_path: Path, monkeypatch):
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
        for file_name, capture_index in (("01_detail_01.jpg", "01"), ("01_detail_02.jpg", "02")):
            writer.writerow(
                {
                    "sample_group": "01",
                    "page_type": "detail",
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
    Image.new("RGB", (750, 4000), color=(255, 255, 255)).save(screenshots / "01_detail_01.jpg", format="JPEG")
    Image.new("RGB", (750, 4000), color=(255, 255, 255)).save(screenshots / "01_detail_02.jpg", format="JPEG")

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    band_results = {
        "01_detail_01_title_price.jpg": [
            [[[20, 920], [220, 920], [220, 970], [20, 970]], "券后￥128", 0.99],
            [[[20, 990], [710, 990], [710, 1060], [20, 1060]], "莱芜黑猪礼盒装", 0.97],
        ],
        "01_detail_01_service.jpg": [],
        "01_detail_01_sku.jpg": [],
        "01_detail_01_shop.jpg": [],
        "01_detail_01_title_focus.jpg": [],
        "01_detail_02_title_price.jpg": [
            [[[20, 875], [80, 875], [80, 910], [20, 910]], "淘宝", 0.99],
            [[[530, 920], [700, 920], [700, 970], [530, 970]], "已售200+", 0.98],
        ],
        "01_detail_02_service.jpg": [
            [[[20, 100], [150, 100], [150, 140], [20, 140]], "山东济南", 0.96],
            [[[160, 100], [330, 100], [330, 140], [160, 140]], "快递: 免运费", 0.96],
        ],
        "01_detail_02_sku.jpg": [],
        "01_detail_02_shop.jpg": [
            [[[20, 0], [260, 0], [260, 40], [20, 40]], "莱芜黑猪旗舰店", 0.96],
            [[[280, 0], [430, 0], [430, 40], [280, 40]], "1.2万粉丝", 0.96],
        ],
    }
    monkeypatch.setattr(module, "run_ocr_image", lambda engine, image_path: band_results[image_path.name])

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

    assert len(detail_rows) == 1
    assert detail_rows[0]["sample_group"] == "01"
    assert detail_rows[0]["screenshot_file"] == "01_detail_01.jpg"
    assert detail_rows[0]["raw_title"] == "莱芜黑猪礼盒装"
    assert detail_rows[0]["raw_price_text"] == "券后￥128"
    assert detail_rows[0]["raw_shop_platform_badge"] == "淘宝"
    assert detail_rows[0]["raw_sales_text"] == "已售200+"
    assert detail_rows[0]["raw_delivery_text"] == "山东济南 | 快递: 免运费"
    assert detail_rows[0]["raw_shop_name"] == "莱芜黑猪旗舰店"
    assert detail_rows[0]["raw_shop_fans_text"] == "1.2万粉丝"


def test_run_extraction_uses_title_focus_crop_for_first_detail_page(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    session_root = tmp_path / "data/brands/laiwu_heizhu/pipelines/taobao/manual_screenshots/01_raw/sessions/20260425_laiwu_heizhu_manual"
    write_manifest(session_root)
    Image.new("RGB", (1170, 3168), color=(255, 255, 255)).save(session_root / "screenshots" / "01_detail_01.jpg", format="JPEG")

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    band_results = {
        "01_detail_01_title_price.jpg": [
            [[[20, 920], [220, 920], [220, 970], [20, 970]], "券后￥128", 0.99],
            [[[20, 990], [710, 990], [710, 1060], [20, 1060]], "先用后付", 0.97],
        ],
        "01_detail_01_service.jpg": [],
        "01_detail_01_sku.jpg": [],
        "01_detail_01_shop.jpg": [],
        "01_detail_01_title_focus.jpg": [
            [[[182, 40], [322, 40], [322, 80], [182, 80]], "淘宝吃货", 0.98],
            [[[340, 38], [980, 38], [980, 82], [340, 82]], "山东特产莱芜口镇香肠风干肠腊肠猪肉肠", 0.98],
            [[[70, 125], [620, 125], [620, 168], [70, 168]], "手工灌肠250g真空熟食咸味", 0.98],
            [[[1231, 128], [1310, 128], [1310, 170], [1231, 170]], "兰送礼", 0.98],
            [[[148, 440], [430, 440], [430, 480], [148, 480]], "预计今天发货，后天送达", 0.98],
        ],
    }
    monkeypatch.setattr(module, "run_ocr_image", lambda engine, image_path: band_results[image_path.name])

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
    title_focus_crop = written.detail_csv.parent / "bands" / "01" / "01_detail_01_title_focus.jpg"
    title_focus_ocr = written.detail_csv.parent / "screens" / "01" / "01_detail_01_title_focus.ocr.txt"

    assert detail_rows[0]["raw_title"] == "山东特产莱芜口镇香肠风干肠腊肠猪肉肠手工灌肠250g真空熟食咸味"
    assert title_focus_crop.exists()
    assert Image.open(title_focus_crop).size == (1170, 650)
    assert title_focus_ocr.read_text(encoding="utf-8") == (
        "山东特产莱芜口镇香肠风干肠腊肠猪肉肠\n"
        "淘宝吃货\n"
        "手工灌肠250g真空熟食咸味\n"
        "兰送礼\n"
        "预计今天发货，后天送达\n"
    )
