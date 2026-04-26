from __future__ import annotations

import argparse
import importlib
from pathlib import Path
import shutil
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


core = importlib.import_module("scripts.taobao.07_build_comment_research_tables_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build Taobao research tables from OCR outputs.")
    parser.add_argument("--comment-csv", type=Path, required=True, help="Taobao comment OCR CSV")
    parser.add_argument("--detail-csv", type=Path, required=True, help="Taobao detail-top OCR CSV")
    parser.add_argument("--output-root", type=Path, required=True, help="Research output root directory")
    return parser.parse_args(argv)


def run_build(args: argparse.Namespace) -> dict[str, Path]:
    outputs = core.build_research_tables(
        comment_csv=Path(args.comment_csv),
        detail_csv=Path(args.detail_csv),
        output_root=Path(args.output_root),
    )
    output_root = Path(args.output_root)
    brand_slug = ""
    with outputs["brand_research_sample_csv"].open(encoding="utf-8-sig", newline="") as handle:
        next(handle)
        first_row = next(handle, "")
    if first_row:
        brand_slug = first_row.split(",")[0].strip().lstrip("\ufeff")
    if brand_slug:
        delivery_root = REPO_ROOT / "outputs" / "research_delivery"
        delivery_root.mkdir(parents=True, exist_ok=True)
        delivery_csv = delivery_root / f"{brand_slug}_taobao_comment_master.csv"
        shutil.copyfile(outputs["comment_master_csv"], delivery_csv)
        outputs["delivery_comment_master_csv"] = delivery_csv
    return outputs


def main(argv: list[str] | None = None) -> int:
    outputs = run_build(parse_args(argv))
    print(outputs["comment_master_csv"])
    print(outputs["detail_evidence_csv"])
    print(outputs["brand_research_sample_csv"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
