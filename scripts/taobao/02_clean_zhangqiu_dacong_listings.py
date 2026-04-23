from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.taobao._listing_cleaner import CleanerConfig, build_clean_outputs


@dataclass(frozen=True)
class CleanerRunResult:
    full_output_path: Path
    sample_output_path: Path
    full_records: int
    sample_records: int


def default_paths(repo_root: Path = REPO_ROOT) -> tuple[Path, Path]:
    input_path = (
        repo_root
        / "data/brands/zhangqiu_dacong/pipelines/taobao/listings/01_raw/taobao_listings_raw.csv"
    )
    output_dir = (
        repo_root
        / "data/brands/zhangqiu_dacong/pipelines/taobao/listings/02_clean"
    )
    return input_path, output_dir


def build_config() -> CleanerConfig:
    return CleanerConfig(
        keyword_a="章丘",
        keyword_b="大葱",
        exact_phrase="章丘大葱",
        keyword_a_alias="has_zhangqiu",
        keyword_b_alias="has_dacong",
        sales_flag_alias="sales_gt_10",
        min_sales=10,
        exclude_seed_from_sample=False,
        exclude_other_scallion_type_from_sample=False,
    )


def clean_zhangqiu_dacong_listings(
    input_path: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> CleanerRunResult:
    default_input_path, default_output_dir = default_paths()
    resolved_input_path = Path(input_path) if input_path is not None else default_input_path
    resolved_output_dir = Path(output_dir) if output_dir is not None else default_output_dir

    full_df, analysis_df = build_clean_outputs(
        resolved_input_path,
        build_config(),
        output_dir=resolved_output_dir,
    )

    return CleanerRunResult(
        full_output_path=resolved_output_dir / "taobao_cleaned_full.csv",
        sample_output_path=resolved_output_dir / "taobao_analysis_sample.csv",
        full_records=len(full_df),
        sample_records=len(analysis_df),
    )


def parse_args() -> argparse.Namespace:
    default_input_path, default_output_dir = default_paths()
    parser = argparse.ArgumentParser(
        description="Clean Zhangqiu Dacong Taobao listing exports into the formal pipeline directory.",
    )
    parser.add_argument(
        "--input",
        default=str(default_input_path),
        help="Raw Taobao listing CSV. Defaults to the Zhangqiu Dacong pipeline raw file.",
    )
    parser.add_argument(
        "--output-dir",
        default=str(default_output_dir),
        help="Directory for taobao_cleaned_full.csv and taobao_analysis_sample.csv.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = clean_zhangqiu_dacong_listings(args.input, args.output_dir)
    print("Zhangqiu Dacong Taobao listing clean complete.")
    print(f"Cleaned records: {result.full_records}")
    print(f"Analysis sample records: {result.sample_records}")
    print(f"Full output: {result.full_output_path}")
    print(f"Sample output: {result.sample_output_path}")


if __name__ == "__main__":
    main()
