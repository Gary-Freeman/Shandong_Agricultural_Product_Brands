from __future__ import annotations

import importlib.util
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "scripts/pinduoduo/02_clean_yicheng_shiliu_listings.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location(
        "tests.pinduoduo.test_clean_yicheng_shiliu_listings_cli__module",
        MODULE_PATH,
    )
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_direct_help_works_from_repo_root():
    result = subprocess.run(
        [sys.executable, str(MODULE_PATH), "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert "--brand-slug" in result.stdout
    assert "yicheng_shiliu" in result.stdout
    assert "--input" in result.stdout
    assert "--output-dir" in result.stdout


def test_parse_args_requires_yicheng_shiliu_brand_slug():
    module = load_cli_module()

    with pytest.raises(SystemExit):
        module.parse_args([])

    with pytest.raises(SystemExit):
        module.parse_args(["--brand-slug", "boshan_mihoutao"])

    args = module.parse_args(["--brand-slug", "yicheng_shiliu"])
    assert args.brand_slug == "yicheng_shiliu"
    assert args.repo_root == module.REPO_ROOT
    assert args.input is None
    assert args.output_dir is None


def test_default_input_path_uses_raw_csv():
    module = load_cli_module()
    repo_root = Path("/tmp/repo")

    assert module.default_input_path(repo_root, "yicheng_shiliu") == (
        repo_root
        / "data/brands/yicheng_shiliu/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv"
    )


def test_default_output_dir_follows_repo_layout():
    module = load_cli_module()
    repo_root = Path("/tmp/repo")

    assert module.default_output_dir(repo_root, "yicheng_shiliu") == (
        repo_root / "data/brands/yicheng_shiliu/pipelines/pinduoduo/listings/02_clean"
    )


def test_run_cleaning_calls_build_clean_outputs(tmp_path, monkeypatch):
    module = load_cli_module()
    called = {}

    def fake_build_clean_outputs(source, output_dir=None):
        called["source"] = source
        called["output_dir"] = output_dir
        return (Path("full.csv"), Path("analysis.csv"), Path("exclusion.csv"))

    monkeypatch.setattr(module, "build_clean_outputs", fake_build_clean_outputs)
    args = Namespace(
        brand_slug="yicheng_shiliu",
        repo_root=tmp_path,
        input=tmp_path / "input.csv",
        output_dir=tmp_path / "clean",
    )

    result = module.run_cleaning(args)

    assert result == (
        tmp_path / "clean" / "pinduoduo_cleaned_full.csv",
        tmp_path / "clean" / "pinduoduo_analysis_sample.csv",
        tmp_path / "clean" / "pinduoduo_exclusion_sample.csv",
        tmp_path / "clean" / "pinduoduo_review_sample.csv",
    )
    assert called["source"] == tmp_path / "input.csv"
    assert called["output_dir"] == tmp_path / "clean"
