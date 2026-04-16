from __future__ import annotations

import importlib.util
import subprocess
import sys
from argparse import Namespace
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = REPO_ROOT / "scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location(
        "tests.pinduoduo.test_clean_zhangqiu_dacong_listings_cli__module",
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
    assert "--input" in result.stdout
    assert "--output-dir" in result.stdout


def test_parse_args_requires_brand_slug():
    module = load_cli_module()

    with pytest.raises(SystemExit):
        module.parse_args([])


def test_parse_args_supports_defaults_and_explicit_paths(tmp_path):
    module = load_cli_module()

    args = module.parse_args(["--brand-slug", "zhangqiu_dacong"])
    assert args.brand_slug == "zhangqiu_dacong"
    assert args.repo_root == module.REPO_ROOT
    assert args.input is None
    assert args.output_dir is None

    explicit_input = tmp_path / "custom_raw.csv"
    explicit_output = tmp_path / "custom_clean"
    args = module.parse_args(
        [
            "--brand-slug",
            "zhangqiu_dacong",
            "--repo-root",
            str(tmp_path),
            "--input",
            str(explicit_input),
            "--output-dir",
            str(explicit_output),
        ]
    )
    assert args.repo_root == tmp_path
    assert args.input == explicit_input
    assert args.output_dir == explicit_output


def test_default_repo_root_follows_script_location_when_cwd_changes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    module = load_cli_module()
    called = {}

    def fake_build_clean_outputs(source, output_dir=None):
        called["source"] = source
        called["output_dir"] = output_dir
        return (Path("full.csv"), Path("analysis.csv"), Path("exclusion.csv"))

    monkeypatch.setattr(module, "build_clean_outputs", fake_build_clean_outputs)

    args = module.parse_args(["--brand-slug", "zhangqiu_dacong"])

    assert args.repo_root == module.REPO_ROOT

    result = module.run_cleaning(args)

    assert called["source"] == (
        module.REPO_ROOT
        / "data"
        / "brands"
        / "zhangqiu_dacong"
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "01_raw"
        / "pinduoduo_listings_raw.csv"
    )
    assert called["output_dir"] == (
        module.REPO_ROOT
        / "data"
        / "brands"
        / "zhangqiu_dacong"
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "02_clean"
    )
    assert result == (
        module.REPO_ROOT
        / "data"
        / "brands"
        / "zhangqiu_dacong"
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "02_clean"
        / "pinduoduo_cleaned_full.csv",
        module.REPO_ROOT
        / "data"
        / "brands"
        / "zhangqiu_dacong"
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "02_clean"
        / "pinduoduo_analysis_sample.csv",
        module.REPO_ROOT
        / "data"
        / "brands"
        / "zhangqiu_dacong"
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "02_clean"
        / "pinduoduo_exclusion_sample.csv",
    )


def test_default_paths_follow_repo_layout():
    module = load_cli_module()
    repo_root = Path("/tmp/repo")

    assert module.default_input_path(repo_root, "zhangqiu_dacong") == (
        repo_root / "data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv"
    )
    assert module.default_output_dir(repo_root, "zhangqiu_dacong") == (
        repo_root / "data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean"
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
        brand_slug="zhangqiu_dacong",
        repo_root=tmp_path,
        input=tmp_path / "input.csv",
        output_dir=tmp_path / "clean",
    )

    result = module.run_cleaning(args)

    assert result == (
        tmp_path / "clean" / "pinduoduo_cleaned_full.csv",
        tmp_path / "clean" / "pinduoduo_analysis_sample.csv",
        tmp_path / "clean" / "pinduoduo_exclusion_sample.csv",
    )
    assert called["source"] == tmp_path / "input.csv"
    assert called["output_dir"] == tmp_path / "clean"
