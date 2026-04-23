from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/04_archive_manual_screenshots.py"
BRAND_NAME = "\u7ae0\u4e18\u5927\u8471"


def load_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.archive_manual_screenshots", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_fake_jpg(path: Path, marker: bytes = b"fake-jpg") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(marker)


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def archive_args(
    *,
    repo_root: Path,
    source_dir: Path,
    output_dir: Path | None = None,
    overwrite: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        repo_root=repo_root,
        source_dir=source_dir,
        output_dir=output_dir,
        brand_slug="zhangqiu_dacong",
        brand_name=BRAND_NAME,
        session_id="20260422_taobao_search_filtered",
        overwrite=overwrite,
    )


def test_collect_screenshot_records_parses_expected_names_and_lists_invalid_jpgs(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / BRAND_NAME
    write_fake_jpg(source_dir / "01_detail_01.jpg")
    write_fake_jpg(source_dir / "01_comment_01.jpg")
    write_fake_jpg(source_dir / "bad_name.jpg")
    (source_dir / f"{BRAND_NAME}.py").write_text("print('helper')", encoding="utf-8")

    records, invalid_jpgs = module.collect_screenshot_records(source_dir)

    assert [record.file_name for record in records] == ["01_detail_01.jpg", "01_comment_01.jpg"]
    assert [path.name for path in invalid_jpgs] == ["bad_name.jpg"]
    assert records[0].sample_group == "01"
    assert records[0].page_type == "detail"
    assert records[0].relative_path == "screenshots/01_detail_01.jpg"


def test_archive_writes_metadata_manifest_and_copies_only_matching_jpgs(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / BRAND_NAME
    for group in ("01", "02"):
        write_fake_jpg(source_dir / f"{group}_detail_01.jpg", marker=f"{group}-detail".encode())
        write_fake_jpg(source_dir / f"{group}_comment_01.jpg", marker=f"{group}-comment".encode())
    write_fake_jpg(source_dir / "ignore_me.jpg")
    (source_dir / f"{BRAND_NAME}.py").write_text("print('helper')", encoding="utf-8")

    result = module.run(archive_args(repo_root=tmp_path, source_dir=source_dir))

    assert result.group_count == 2
    assert result.copied_count == 4
    assert result.manifest_count == 4
    assert result.session_dir == (
        tmp_path
        / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered"
    )
    assert (result.screenshot_dir / "01_detail_01.jpg").read_bytes() == b"01-detail"
    assert not (result.screenshot_dir / "ignore_me.jpg").exists()
    assert (source_dir / "01_detail_01.jpg").exists()
    assert (source_dir / f"{BRAND_NAME}.py").exists()

    metadata = json.loads(result.metadata_path.read_text(encoding="utf-8"))
    assert metadata["brand_slug"] == "zhangqiu_dacong"
    assert metadata["brand_name"] == BRAND_NAME
    assert metadata["platform"] == "taobao"
    assert metadata["capture_method"] == "manual_screenshot"
    assert metadata["sample_group_count"] == 2
    assert metadata["screenshot_file_count"] == 4
    assert metadata["invalid_jpg_files"] == ["ignore_me.jpg"]
    assert metadata["relationship_to_existing_data"] == "new_independent_sample_not_linked_to_existing_targets"

    manifest_rows = read_manifest(result.manifest_path)
    assert [row["sample_group"] for row in manifest_rows] == ["01", "01", "02", "02"]
    assert [row["page_type"] for row in manifest_rows] == ["detail", "comment", "detail", "comment"]
    assert manifest_rows[0]["relative_path"] == "screenshots/01_detail_01.jpg"
    assert manifest_rows[0]["brand_name"] == BRAND_NAME
    assert manifest_rows[0]["notes"] == ""


def test_archive_marks_missing_pair_in_manifest_notes(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / BRAND_NAME
    write_fake_jpg(source_dir / "03_detail_01.jpg")

    result = module.run(archive_args(repo_root=tmp_path, source_dir=source_dir))

    manifest_rows = read_manifest(result.manifest_path)
    assert len(manifest_rows) == 1
    assert manifest_rows[0]["sample_group"] == "03"
    assert manifest_rows[0]["page_type"] == "detail"
    assert manifest_rows[0]["notes"] == "missing_comment"
    metadata = json.loads(result.metadata_path.read_text(encoding="utf-8"))
    assert metadata["missing_pairs"] == {"03": ["comment"]}


def test_archive_refuses_existing_session_without_overwrite(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / BRAND_NAME
    write_fake_jpg(source_dir / "01_detail_01.jpg")
    write_fake_jpg(source_dir / "01_comment_01.jpg")
    session_dir = (
        tmp_path
        / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered"
    )
    session_dir.mkdir(parents=True)

    with pytest.raises(FileExistsError, match="already exists"):
        module.run(archive_args(repo_root=tmp_path, source_dir=source_dir))
