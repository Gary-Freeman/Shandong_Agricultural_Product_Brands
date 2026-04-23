from __future__ import annotations

import argparse
import csv
import importlib
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

try:
    build_clean_outputs = importlib.import_module(
        "scripts.pinduoduo.02_clean_boshan_mihoutao_listings_core"
    ).build_clean_outputs
except ModuleNotFoundError as exc:  # pragma: no cover - exercised when core helper is not ready
    _BUILD_CLEAN_OUTPUTS_IMPORT_ERROR = exc

    def build_clean_outputs(*args, **kwargs):  # type: ignore[no-redef]
        raise ModuleNotFoundError(
            "scripts.pinduoduo.02_clean_boshan_mihoutao_listings_core is not available yet"
        ) from _BUILD_CLEAN_OUTPUTS_IMPORT_ERROR


def default_input_path(repo_root: Path, brand_slug: str) -> Path:
    raw_dir = (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "pinduoduo"
        / "listings"
        / "01_raw"
    )
    ocr_candidates = sorted(raw_dir.glob("ocr_recovered/*/pinduoduo_listings_raw_ocr.csv"))
    if ocr_candidates:
        return ocr_candidates[-1]
    return raw_dir / "pinduoduo_listings_raw.csv"


def default_output_dir(repo_root: Path, brand_slug: str) -> Path:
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


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pinduoduo Boshan mihoutao listing cleaner CLI")
    parser.add_argument("--brand-slug", required=True, choices=["boshan_mihoutao"], help="Brand slug")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Repository root path")
    parser.add_argument("--input", type=Path, default=None, help="Input raw CSV path")
    parser.add_argument("--output-dir", type=Path, default=None, help="Output directory for clean CSV files")
    return parser.parse_args(argv)


def run_cleaning(args: argparse.Namespace) -> tuple[Path, Path, Path, Path]:
    repo_root = Path(args.repo_root)
    input_path = Path(args.input) if args.input is not None else default_input_path(repo_root, args.brand_slug)
    output_dir = Path(args.output_dir) if args.output_dir is not None else default_output_dir(repo_root, args.brand_slug)

    full_df, analysis_df, exclusion_df = build_clean_outputs(input_path, output_dir=output_dir)
    review_path = output_dir / "pinduoduo_review_sample.csv"
    print(
        "\u62fc\u591a\u591a\u6e05\u6d17\u5b8c\u6210\uff1a"
        f"full={_row_count(full_df)}\uff0c"
        f"analysis={_row_count(analysis_df)}\uff0c"
        f"exclusion={_row_count(exclusion_df)}\uff0c"
        f"review={_row_count(review_path)}\uff0c"
        f"\u8f93\u5165={input_path}\uff0c"
        f"\u8f93\u51fa\u76ee\u5f55={output_dir}"
    )
    return (
        output_dir / "pinduoduo_cleaned_full.csv",
        output_dir / "pinduoduo_analysis_sample.csv",
        output_dir / "pinduoduo_exclusion_sample.csv",
        review_path,
    )


def _row_count(value: object) -> int:
    shape = getattr(value, "shape", None)
    if shape is not None:
        try:
            return int(shape[0])
        except (TypeError, ValueError, IndexError):
            pass
    if isinstance(value, (str, Path)):
        path = Path(value)
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as handle:
                return sum(1 for _ in csv.DictReader(handle))
        return 0
    try:
        return len(value)  # type: ignore[arg-type]
    except TypeError:
        return 0


def main() -> None:
    args = parse_args()
    run_cleaning(args)


if __name__ == "__main__":
    main()
