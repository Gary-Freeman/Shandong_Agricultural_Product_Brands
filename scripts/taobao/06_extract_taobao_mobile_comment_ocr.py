from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import importlib
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


core = importlib.import_module("scripts.taobao.06_extract_taobao_mobile_comment_ocr_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract Taobao comment fields from manual screenshots via OCR.")
    parser.add_argument("--session-root", type=Path, required=True, help="Manual screenshot source session directory")
    parser.add_argument("--output-dir", type=Path, default=None, help="OCR output directory")
    parser.add_argument("--detail-csv", type=Path, default=None, help="Detail top OCR CSV used for title/shop backfill")
    parser.add_argument("--min-confidence", type=float, default=0.5, help="Minimum OCR confidence to keep")
    parser.add_argument("--max-images", type=int, default=None, help="Limit comment images for a quick probe")
    parser.add_argument("--overwrite", action="store_true", help="Allow writing into an existing output directory")
    return parser.parse_args(argv)


def default_output_dir(session_root: Path) -> Path:
    session_root = Path(session_root)
    manual_root = session_root.parents[2]
    return manual_root / "02_ocr" / "comments" / session_root.name


def default_detail_csv_path(session_root: Path) -> Path:
    session_root = Path(session_root)
    manual_root = session_root.parents[2]
    return manual_root / "02_ocr" / "detail_top" / session_root.name / "taobao_detail_top_raw_ocr.csv"


def create_ocr_engine():
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ModuleNotFoundError as exc:
        raise SystemExit("OCR dependency is missing. Run: uv sync") from exc
    return RapidOCR()


def run_ocr_image(engine: object, image_path: Path):
    result, _ = engine(str(image_path))
    return result or []


def capture_time_text() -> str:
    try:
        tz = ZoneInfo("Asia/Shanghai")
    except Exception:
        tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def read_json(path: Path) -> dict[str, object]:
    return json.loads(path.read_text(encoding="utf-8"))


def run_extraction(args: argparse.Namespace):
    session_root = Path(args.session_root)
    output_dir = Path(args.output_dir) if args.output_dir is not None else default_output_dir(session_root)
    if output_dir.exists() and not args.overwrite:
        raise FileExistsError(f"Target OCR output directory already exists: {output_dir}")

    detail_csv = Path(args.detail_csv) if args.detail_csv is not None else default_detail_csv_path(session_root)
    if not detail_csv.exists():
        raise FileNotFoundError(f"Detail top OCR CSV not found: {detail_csv}")

    source_metadata = read_json(session_root / "metadata.json")
    source_session_id = str(source_metadata.get("session_id") or session_root.name)
    records = core.read_comment_manifest_records(session_root / "screenshot_manifest.csv")
    if args.max_images is not None:
        records = records[: int(args.max_images)]

    detail_lookup = core.read_detail_lookup(detail_csv)
    engine = create_ocr_engine()
    all_blocks: list[object] = []
    comment_rows: list[dict[str, str]] = []
    exclusion_rows: list[dict[str, str]] = []

    for record in records:
        image_path = session_root / record.relative_path
        ocr_result = run_ocr_image(engine, image_path)
        blocks = core.ocr_result_to_blocks(
            source_session_id=source_session_id,
            sample_group=record.sample_group,
            page_type=record.page_type,
            capture_index=record.capture_index,
            screenshot_path=record.relative_path,
            ocr_result=ocr_result,
            min_confidence=float(args.min_confidence),
        )
        ocr_path = f"screens/{record.sample_group}/ocr.txt"
        extracted = core.extract_comment_rows(record, blocks, detail_lookup=detail_lookup, ocr_path=ocr_path)
        all_blocks.extend(blocks)
        comment_rows.extend(extracted.comment_rows)
        exclusion_rows.extend(extracted.exclusion_rows)
        print(
            f"comment {record.sample_group}: ocr_blocks={len(blocks)} "
            f"comments={len(extracted.comment_rows)} exclusions={len(extracted.exclusion_rows)}"
        )

    comment_rows = core.reindex_comment_rows(comment_rows)

    return core.write_ocr_outputs(
        output_dir=output_dir,
        ocr_blocks=all_blocks,
        comment_rows=comment_rows,
        exclusion_rows=exclusion_rows,
        metadata={
            "source_session_id": source_session_id,
            "source_session_root": str(session_root),
            "detail_csv_path": str(detail_csv),
            "brand_slug": str(source_metadata.get("brand_slug", "")),
            "brand_name": str(source_metadata.get("brand_name", "")),
            "platform": "taobao",
            "stage_name": "manual_screenshot_comment_ocr",
            "ocr_engine": "rapidocr_onnxruntime",
            "min_confidence": float(args.min_confidence),
            "comment_image_count": len(records),
            "ocr_block_count": len(all_blocks),
            "comment_row_count": len(comment_rows),
            "exclusion_row_count": len(exclusion_rows),
            "parser_version": core.PARSER_VERSION,
            "created_at": capture_time_text(),
            "notes": "Each output row represents one visible valid comment candidate from a manual screenshot. Detail title and shop name are backfilled from detail-top OCR output by source_session_id + sample_group.",
        },
    )


def main(argv: list[str] | None = None) -> None:
    written = run_extraction(parse_args(argv))
    print(f"Taobao comment OCR complete: comments={written.comment_csv} blocks={written.blocks_csv}")


if __name__ == "__main__":
    main()
