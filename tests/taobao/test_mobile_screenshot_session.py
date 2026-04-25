from __future__ import annotations

import csv
import importlib
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

from PIL import Image


def load_core_module():
    return importlib.import_module("scripts.taobao.04_build_taobao_mobile_screenshot_session_core")


CLI_MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/04_build_taobao_mobile_screenshot_session.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.mobile_screenshot_session_cli_module", CLI_MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_classify_screen_form_uses_5000px_threshold():
    core = load_core_module()

    assert core.classify_screen_form(3168, long_screenshot_threshold=5000) == "short"
    assert core.classify_screen_form(5000, long_screenshot_threshold=5000) == "long"
    assert core.classify_screen_form(11914, long_screenshot_threshold=5000) == "long"


def test_parse_source_timestamp_extracts_sortable_timestamp():
    core = load_core_module()

    parsed = core.parse_source_timestamp("Screenshot_2026-04-25-00-16-30-89_090d9ae4.JPG")

    assert parsed is not None
    assert parsed.isoformat(timespec="milliseconds") == "2026-04-25T00:16:30.890"


def test_classify_page_type_from_ocr_texts():
    core = load_core_module()

    assert core.classify_page_type(["券后￥28.47", "已售1万+", "进店", "规格"]) == "detail"
    assert core.classify_page_type(["超赞", "已购5斤装", "1周前"]) == "comment"
    assert core.classify_page_type(["随机文本", "别的信息"]) == "detail"


def test_classify_page_type_handles_split_comment_tabs_and_detail_modules():
    core = load_core_module()

    assert core.classify_page_type(["超赞|已购【五香咸味】250g*4袋", "2个月前", "点赞", "点踩"]) == "comment"
    assert core.classify_page_type(["宝贝", "详情", "推荐", "退货宝", "极速退款", "共14款"]) == "detail"


def test_probe_box_for_long_screenshot_only_reads_top_region():
    core = load_core_module()

    assert core.classification_probe_box(image_width=1440, image_height=3168, screen_form="short") == (0, 0, 1440, 3168)
    assert core.classification_probe_box(image_width=1440, image_height=12000, screen_form="long") == (0, 0, 1440, 2400)


def test_build_manifest_rows_groups_short_screenshots_by_phase_transition():
    core = load_core_module()

    records = [
        core.ClassifiedScreenshot(
            source_path=Path("Screenshot_2026-04-25-00-16-30-89.JPG"),
            source_file="Screenshot_2026-04-25-00-16-30-89.JPG",
            source_timestamp=core.parse_source_timestamp("Screenshot_2026-04-25-00-16-30-89.JPG"),
            screen_form="short",
            page_type="detail",
            image_width=1440,
            image_height=3168,
        ),
        core.ClassifiedScreenshot(
            source_path=Path("Screenshot_2026-04-25-00-16-54-80.JPG"),
            source_file="Screenshot_2026-04-25-00-16-54-80.JPG",
            source_timestamp=core.parse_source_timestamp("Screenshot_2026-04-25-00-16-54-80.JPG"),
            screen_form="short",
            page_type="detail",
            image_width=1440,
            image_height=3168,
        ),
        core.ClassifiedScreenshot(
            source_path=Path("Screenshot_2026-04-25-00-46-03-38.JPG"),
            source_file="Screenshot_2026-04-25-00-46-03-38.JPG",
            source_timestamp=core.parse_source_timestamp("Screenshot_2026-04-25-00-46-03-38.JPG"),
            screen_form="short",
            page_type="comment",
            image_width=1440,
            image_height=3168,
        ),
        core.ClassifiedScreenshot(
            source_path=Path("Screenshot_2026-04-25-00-49-03-62.JPG"),
            source_file="Screenshot_2026-04-25-00-49-03-62.JPG",
            source_timestamp=core.parse_source_timestamp("Screenshot_2026-04-25-00-49-03-62.JPG"),
            screen_form="short",
            page_type="detail",
            image_width=1440,
            image_height=3168,
        ),
    ]

    manifest_rows, metadata = core.build_manifest_rows(
        records,
        brand_slug="laiwu_heizhu",
        brand_name="莱芜黑猪",
        platform="taobao",
        source_batch="20260425_laiwu_heizhu_manual",
    )

    assert [row["file_name"] for row in manifest_rows] == [
        "01_detail_01.jpg",
        "01_detail_02.jpg",
        "01_comment_01.jpg",
        "02_detail_01.jpg",
    ]
    assert [row["sample_group"] for row in manifest_rows] == ["01", "01", "01", "02"]
    assert [row["capture_index"] for row in manifest_rows] == ["01", "02", "01", "01"]
    assert [row["page_index_within_group"] for row in manifest_rows] == ["01", "02", "03", "01"]
    assert [row["page_role_phase"] for row in manifest_rows] == [
        "detail_phase",
        "detail_phase",
        "comment_phase",
        "detail_phase",
    ]
    assert metadata["group_count"] == 2
    assert metadata["comment_page_count"] == 1


def test_run_extraction_writes_session_manifest_and_normalized_images(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    source_dir = tmp_path / "laiwu_heizhu_jpg"
    source_dir.mkdir()
    session_root = tmp_path / "data/brands/laiwu_heizhu/pipelines/taobao/manual_screenshots/01_raw/sessions/20260425_laiwu_heizhu_manual"

    files = [
        ("Screenshot_2026-04-25-00-16-30-89.JPG", 3168),
        ("Screenshot_2026-04-25-00-16-54-80.JPG", 3168),
        ("Screenshot_2026-04-25-00-46-03-38.JPG", 3168),
        ("Screenshot_2026-04-25-00-49-03-62.JPG", 3168),
    ]
    for name, height in files:
        Image.new("RGB", (1440, height), color=(255, 255, 255)).save(source_dir / name, format="JPEG")

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    ocr_by_name = {
        "Screenshot_2026-04-25-00-16-30-89.JPG": [
            [[[20, 100], [120, 100], [120, 150], [20, 150]], "券后￥28.47", 0.99],
            [[[20, 170], [120, 170], [120, 220], [20, 220]], "已售1万+", 0.99],
        ],
        "Screenshot_2026-04-25-00-16-54-80.JPG": [
            [[[20, 100], [120, 100], [120, 150], [20, 150]], "规格", 0.99],
            [[[20, 170], [120, 170], [120, 220], [20, 220]], "进店", 0.99],
        ],
        "Screenshot_2026-04-25-00-46-03-38.JPG": [
            [[[20, 100], [260, 100], [260, 150], [20, 150]], "超赞|已购【五香咸味】250g*4袋", 0.99],
            [[[20, 170], [120, 170], [120, 220], [20, 220]], "2个月前", 0.99],
        ],
        "Screenshot_2026-04-25-00-49-03-62.JPG": [
            [[[20, 100], [120, 100], [120, 150], [20, 150]], "已售200+", 0.99],
            [[[20, 170], [120, 170], [120, 220], [20, 220]], "进店", 0.99],
        ],
    }
    monkeypatch.setattr(module, "run_ocr_image", lambda engine, image_path: ocr_by_name[image_path.name])

    written = module.run_extraction(
        SimpleNamespace(
            source_dir=source_dir,
            session_root=session_root,
            brand_slug="laiwu_heizhu",
            brand_name="莱芜黑猪",
            session_id="20260425_laiwu_heizhu_manual",
            long_screenshot_threshold=5000,
            overwrite=False,
        )
    )

    manifest_rows = list(csv.DictReader(written.manifest_csv.open(encoding="utf-8-sig")))
    metadata = json.loads(written.metadata_json.read_text(encoding="utf-8"))

    assert [row["file_name"] for row in manifest_rows] == [
        "01_detail_01.jpg",
        "01_detail_02.jpg",
        "01_comment_01.jpg",
        "02_detail_01.jpg",
    ]
    assert [row["page_type"] for row in manifest_rows] == ["detail", "detail", "comment", "detail"]
    assert [row["screen_form"] for row in manifest_rows] == ["short", "short", "short", "short"]
    assert [row["raw_source_file"] for row in manifest_rows] == [name for name, _ in files]
    assert metadata["group_count"] == 2
    assert metadata["image_count"] == 4
    assert metadata["long_screenshot_threshold"] == 5000
    assert (session_root / "screenshots" / "01_detail_01.jpg").exists()
    assert (session_root / "screenshots" / "01_detail_02.jpg").exists()
    assert (session_root / "screenshots" / "01_comment_01.jpg").exists()
    assert (session_root / "screenshots" / "02_detail_01.jpg").exists()


def test_run_extraction_uses_top_probe_for_long_screenshot_classification(tmp_path: Path, monkeypatch):
    module = load_cli_module()
    source_dir = tmp_path / "laiwu_heizhu_jpg"
    source_dir.mkdir()
    session_root = tmp_path / "data/brands/laiwu_heizhu/pipelines/taobao/manual_screenshots/01_raw/sessions/20260425_laiwu_heizhu_manual"
    image_path = source_dir / "Screenshot_2026-04-23-11-52-45-50.JPG"
    Image.new("RGB", (1440, 12000), color=(255, 255, 255)).save(image_path, format="JPEG")

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    seen = {}

    def fake_run_ocr_image(engine, probe_path):
        with Image.open(probe_path) as image:
            seen["size"] = image.size
        return [
            [[[20, 100], [220, 100], [220, 150], [20, 150]], "超赞|已购七分瘦咸香口味香肠500g*", 0.99],
            [[[20, 170], [160, 170], [160, 220], [20, 220]], "1年前", 0.99],
            [[[20, 240], [120, 240], [120, 290], [20, 290]], "点赞", 0.99],
        ]

    monkeypatch.setattr(module, "run_ocr_image", fake_run_ocr_image)

    written = module.run_extraction(
        SimpleNamespace(
            source_dir=source_dir,
            session_root=session_root,
            brand_slug="laiwu_heizhu",
            brand_name="莱芜黑猪",
            session_id="20260425_laiwu_heizhu_manual",
            long_screenshot_threshold=5000,
            overwrite=False,
        )
    )

    manifest_rows = list(csv.DictReader(written.manifest_csv.open(encoding="utf-8-sig")))

    assert seen["size"] == (1440, 2400)
    assert manifest_rows[0]["page_type"] == "comment"
