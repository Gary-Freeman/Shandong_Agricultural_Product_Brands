from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import importlib
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

from PIL import Image


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


core = importlib.import_module("scripts.taobao.05_extract_taobao_mobile_detail_ocr_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract Taobao detail top fields from manual screenshots via OCR.")
    parser.add_argument("--session-root", type=Path, required=True, help="Manual screenshot source session directory")
    parser.add_argument("--output-dir", type=Path, default=None, help="OCR output directory")
    parser.add_argument("--min-confidence", type=float, default=0.5, help="Minimum OCR confidence to keep")
    parser.add_argument("--max-images", type=int, default=None, help="Limit detail images for a quick probe")
    parser.add_argument("--overwrite", action="store_true", help="Allow writing into an existing output directory")
    return parser.parse_args(argv)


def default_output_dir(session_root: Path) -> Path:
    session_root = Path(session_root)
    manual_root = session_root.parents[2]
    return manual_root / "02_ocr" / "detail_top" / session_root.name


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


def crop_detail_bands(*, image_path: Path, output_dir: Path, record: core.ScreenshotManifestRecord) -> list[core.DetailBandArtifact]:
    with Image.open(image_path) as image:
        image = image.convert("RGB")
        top_height = min(core.TOP_HEIGHT, image.height)
        probe_height = min(core.SHOP_PROBE_BOTTOM, image.height)
        top_image = image.crop((0, 0, image.width, top_height))
        initial_bands = core.build_detail_bands(image_width=image.width, image_height=probe_height, top_height=core.TOP_HEIGHT)
        refined_bands = core.refine_detail_bands(
            initial_bands,
            core.nominal_row_density_lookup(probe_height, [band.band_bottom for band in initial_bands[:-1]]),
        )

        artifacts: list[core.DetailBandArtifact] = []
        for band in refined_bands:
            effective_band = band
            if band.band_name == "shop":
                effective_band = core.DetailBand(
                    band_name=band.band_name,
                    band_index=band.band_index,
                    band_top=band.band_top,
                    band_bottom=probe_height,
                )
            if effective_band.band_bottom <= effective_band.band_top:
                continue
            crop_rel_path = core.build_band_crop_path(
                sample_group=record.sample_group,
                file_name=record.file_name,
                band_name=effective_band.band_name,
            )
            ocr_rel_path = core.build_band_ocr_path(
                sample_group=record.sample_group,
                file_name=record.file_name,
                band_name=effective_band.band_name,
            )
            crop_path = output_dir / crop_rel_path
            crop_path.parent.mkdir(parents=True, exist_ok=True)
            image.crop((0, effective_band.band_top, image.width, effective_band.band_bottom)).save(crop_path, format="JPEG")
            artifacts.append(
                core.DetailBandArtifact(
                    band=effective_band,
                    crop_path=crop_path,
                    ocr_path=output_dir / ocr_rel_path,
                )
            )
        if record.capture_index == "01":
            title_focus_band = core.build_title_focus_band(image_height=image.height)
            if title_focus_band is not None:
                crop_rel_path = core.build_band_crop_path(
                    sample_group=record.sample_group,
                    file_name=record.file_name,
                    band_name=title_focus_band.band_name,
                )
                ocr_rel_path = core.build_band_ocr_path(
                    sample_group=record.sample_group,
                    file_name=record.file_name,
                    band_name=title_focus_band.band_name,
                )
                crop_path = output_dir / crop_rel_path
                crop_path.parent.mkdir(parents=True, exist_ok=True)
                image.crop((0, title_focus_band.band_top, image.width, title_focus_band.band_bottom)).save(
                    crop_path,
                    format="JPEG",
                )
                artifacts.append(
                    core.DetailBandArtifact(
                        band=title_focus_band,
                        crop_path=crop_path,
                        ocr_path=output_dir / ocr_rel_path,
                    )
                )
        return artifacts


def run_extraction(args: argparse.Namespace):
    session_root = Path(args.session_root)
    output_dir = Path(args.output_dir) if args.output_dir is not None else default_output_dir(session_root)
    if output_dir.exists() and not args.overwrite:
        raise FileExistsError(f"Target OCR output directory already exists: {output_dir}")

    source_metadata = read_json(session_root / "metadata.json")
    source_session_id = str(source_metadata.get("session_id") or session_root.name)
    records = core.read_detail_manifest_records(session_root / "screenshot_manifest.csv")
    if args.max_images is not None:
        records = records[: int(args.max_images)]

    engine = create_ocr_engine()
    all_blocks: list[object] = []
    detail_rows_by_group: dict[str, list[dict[str, str]]] = {}
    band_artifacts: list[core.DetailBandArtifact] = []
    for record in records:
        image_path = session_root / record.relative_path
        per_image_blocks: list[core.OcrBlock] = []
        image_band_artifacts = crop_detail_bands(image_path=image_path, output_dir=output_dir, record=record)
        for artifact in image_band_artifacts:
            ocr_result = run_ocr_image(engine, artifact.crop_path)
            band_blocks = core.ocr_result_to_blocks(
                source_session_id=source_session_id,
                sample_group=record.sample_group,
                page_type=record.page_type,
                capture_index=record.capture_index,
                screenshot_path=core.build_band_crop_path(
                    sample_group=record.sample_group,
                    file_name=record.file_name,
                    band_name=artifact.band.band_name,
                ),
                ocr_result=ocr_result,
                min_confidence=float(args.min_confidence),
                y_offset=artifact.band.band_top,
                source_detail_image=record.relative_path,
                band=artifact.band,
            )
            artifact_text = "\n".join(block.text for block in sorted(band_blocks, key=lambda item: (item.top, item.left, item.block_index)))
            if artifact_text:
                artifact_text += "\n"
            band_artifacts.append(
                core.DetailBandArtifact(
                    band=artifact.band,
                    crop_path=artifact.crop_path,
                    ocr_path=artifact.ocr_path,
                    ocr_text=artifact_text,
                )
            )
            per_image_blocks.extend(band_blocks)
        ocr_path = f"screens/{record.sample_group}/ocr.txt"
        detail_rows_by_group.setdefault(record.sample_group, []).append(
            core.extract_detail_top_record(record, per_image_blocks, ocr_path=ocr_path)
        )
        all_blocks.extend(per_image_blocks)
        print(f"detail {record.sample_group}: bands={len(image_band_artifacts)} ocr_blocks={len(per_image_blocks)}")

    detail_rows = [
        core.merge_detail_group_rows(detail_rows_by_group[sample_group])
        for sample_group in sorted(detail_rows_by_group)
    ]

    return core.write_ocr_outputs(
        output_dir=output_dir,
        ocr_blocks=all_blocks,
        detail_rows=detail_rows,
        band_artifacts=band_artifacts,
        metadata={
            "source_session_id": source_session_id,
            "source_session_root": str(session_root),
            "brand_slug": str(source_metadata.get("brand_slug", "")),
            "brand_name": str(source_metadata.get("brand_name", "")),
            "platform": "taobao",
            "stage_name": "manual_screenshot_detail_top_ocr",
            "ocr_engine": "rapidocr_onnxruntime",
            "min_confidence": float(args.min_confidence),
            "top_height": core.TOP_HEIGHT,
            "band_names": [name for name, _, _ in core.BAND_LAYOUT],
            "detail_image_count": len(records),
            "ocr_block_count": len(all_blocks),
            "detail_row_count": len(detail_rows),
            "parser_version": core.PARSER_VERSION,
            "created_at": capture_time_text(),
            "notes": "Full detail screenshots are OCRed for audit, but field extraction only uses top product information before review/detail content.",
        },
    )


def main(argv: list[str] | None = None) -> None:
    written = run_extraction(parse_args(argv))
    print(f"Taobao detail top OCR complete: detail={written.detail_csv} blocks={written.blocks_csv}")


if __name__ == "__main__":
    main()
