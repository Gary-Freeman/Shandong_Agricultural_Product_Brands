from __future__ import annotations

import argparse
import importlib
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


core = importlib.import_module("scripts.pinduoduo.04_build_detail_targets_core")


def default_clean_dir(repo_root: Path, brand_slug: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "02_clean"
    )


def default_output_path(repo_root: Path, brand_slug: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "03_targets"
        / "pinduoduo_detail_targets.csv"
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Pinduoduo detail verification targets")
    parser.add_argument("--brand-slug", required=True, help="Brand slug, for example tengzhou_malingshu")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Repository root path")
    parser.add_argument("--clean-dir", type=Path, default=None, help="Directory containing 02_clean sample CSVs")
    parser.add_argument("--output", type=Path, default=None, help="Output target CSV path")
    return parser.parse_args(argv)


def run(args: argparse.Namespace) -> Path:
    repo_root = Path(args.repo_root)
    clean_dir = Path(args.clean_dir) if args.clean_dir is not None else default_clean_dir(repo_root, args.brand_slug)
    output_path = Path(args.output) if args.output is not None else default_output_path(repo_root, args.brand_slug)

    result = core.build_detail_targets(
        brand_slug=args.brand_slug,
        clean_dir=clean_dir,
        output_path=output_path,
    )
    print(f"Pinduoduo detail targets built: {result}")
    return result


def main(argv: list[str] | None = None) -> None:
    run(parse_args(argv))


if __name__ == "__main__":
    main()
