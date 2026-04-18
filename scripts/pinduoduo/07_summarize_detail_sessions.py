from __future__ import annotations

import argparse
import importlib
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


core = importlib.import_module("scripts.pinduoduo.07_summarize_detail_sessions_core")


def default_details_raw_dir(repo_root: Path, brand_slug: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / "details"
        / "01_raw"
    )


def default_output_path(repo_root: Path, brand_slug: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / "details"
        / "02_extract"
        / "pinduoduo_detail_session_summary.csv"
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Summarize Pinduoduo detail capture sessions")
    parser.add_argument("--brand-slug", required=True, help="Brand slug, for example tengzhou_malingshu")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Repository root path")
    parser.add_argument("--details-raw-dir", type=Path, default=None, help="Directory containing details/01_raw files")
    parser.add_argument("--output", type=Path, default=None, help="Output detail session summary CSV path")
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> Path:
    repo_root = Path(args.repo_root)
    details_raw_dir = (
        Path(args.details_raw_dir)
        if args.details_raw_dir is not None
        else default_details_raw_dir(repo_root, args.brand_slug)
    )
    output_path = Path(args.output) if args.output is not None else default_output_path(repo_root, args.brand_slug)
    result = core.summarize_detail_sessions(
        brand_slug=args.brand_slug,
        details_raw_dir=details_raw_dir,
        output_path=output_path,
    )
    print(f"Pinduoduo detail session summary built: {result}")
    return result


def main(argv: list[str] | None = None) -> None:
    run(parse_args(argv))


if __name__ == "__main__":
    main()
