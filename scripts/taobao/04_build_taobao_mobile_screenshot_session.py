from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import importlib
import json
from pathlib import Path
import sys
import tempfile
from zoneinfo import ZoneInfo

from PIL import Image


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


core = importlib.import_module("scripts.taobao.04_build_taobao_mobile_screenshot_session_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build a normalized Taobao mobile manual screenshot session.")
    parser.add_argument("--source-dir", type=Path, required=True, help="Directory containing raw screenshot files")
    parser.add_argument("--session-root", type=Path, required=True, help="Target normalized session directory")
    parser.add_argument("--brand-slug", required=True, help="Brand slug")
    parser.add_argument("--brand-name", required=True, help="Brand display name")
    parser.add_argument("--session-id", default=None, help="Session id written into metadata and manifest")
    parser.add_argument(
        "--long-screenshot-threshold",
        type=int,
        default=5000,
        help="Pixel height threshold for classifying long screenshots",
    )
    parser.add_argument("--overwrite", action="store_true", help="Allow writing into an existing target session directory")
    return parser.parse_args(argv)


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


def list_source_images(source_dir: Path) -> list[Path]:
    allowed = {".jpg", ".jpeg", ".png", ".webp"}
    return sorted(
        [path for path in Path(source_dir).iterdir() if path.is_file() and path.suffix.lower() in allowed],
        key=lambda path: path.name,
    )


def _ocr_texts(ocr_result: list[object]) -> list[str]:
    texts: list[str] = []
    for item in ocr_result or []:
        try:
            _points, text, _confidence = item
        except (TypeError, ValueError):
            continue
        clean = core.clean_text(text)
        if clean:
            texts.append(clean)
    return texts


def read_probe_texts(
    *,
    engine: object,
    image_path: Path,
    screen_form: str,
) -> list[str]:
    with Image.open(image_path) as image:
        probe_box = core.classification_probe_box(
            image_width=image.width,
            image_height=image.height,
            screen_form=screen_form,
        )
        probe_image = image.crop(probe_box).convert("RGB")
        with tempfile.TemporaryDirectory() as temp_dir:
            probe_path = Path(temp_dir) / image_path.name
            probe_image.save(probe_path, format="JPEG")
            return _ocr_texts(run_ocr_image(engine, probe_path))


def normalize_images(
    *,
    source_images: list[core.ClassifiedScreenshot],
    manifest_rows: list[dict[str, str]],
    session_root: Path,
) -> None:
    screenshots_dir = Path(session_root) / "screenshots"
    screenshots_dir.mkdir(parents=True, exist_ok=True)
    row_by_source = {row["raw_source_file"]: row for row in manifest_rows}
    for image in source_images:
        row = row_by_source[image.source_file]
        output_path = screenshots_dir / row["file_name"]
        with Image.open(image.source_path) as source:
            source.convert("RGB").save(output_path, format="JPEG")


def run_extraction(args: argparse.Namespace):
    source_dir = Path(args.source_dir)
    session_root = Path(args.session_root)
    session_id = str(args.session_id or session_root.name)
    if session_root.exists() and not args.overwrite:
        raise FileExistsError(f"Target session directory already exists: {session_root}")

    engine = create_ocr_engine()
    classified_images: list[core.ClassifiedScreenshot] = []
    invalid_images: list[str] = []

    for image_path in list_source_images(source_dir):
        try:
            with Image.open(image_path) as image:
                width, height = image.size
        except Exception:
            invalid_images.append(image_path.name)
            continue
        screen_form = core.classify_screen_form(
            height,
            long_screenshot_threshold=int(args.long_screenshot_threshold),
        )
        texts = read_probe_texts(engine=engine, image_path=image_path, screen_form=screen_form)
        classified_images.append(
            core.ClassifiedScreenshot(
                source_path=image_path,
                source_file=image_path.name,
                source_timestamp=core.parse_source_timestamp(image_path.name),
                screen_form=screen_form,
                page_type=core.classify_page_type(texts),
                image_width=width,
                image_height=height,
            )
        )

    manifest_rows, metadata = core.build_manifest_rows(
        classified_images,
        brand_slug=args.brand_slug,
        brand_name=args.brand_name,
        platform=core.PLATFORM,
        source_batch=session_id,
    )
    normalize_images(source_images=classified_images, manifest_rows=manifest_rows, session_root=session_root)
    metadata.update(
        {
            "brand_slug": args.brand_slug,
            "brand_name": args.brand_name,
            "platform": core.PLATFORM,
            "session_id": session_id,
            "stage_name": "taobao_mobile_manual_screenshot_session",
            "source_dir": str(source_dir),
            "long_screenshot_threshold": int(args.long_screenshot_threshold),
            "invalid_images": invalid_images,
            "created_at": capture_time_text(),
        }
    )
    return core.write_session_outputs(
        session_root=session_root,
        manifest_rows=manifest_rows,
        metadata=metadata,
    )


def main(argv: list[str] | None = None) -> None:
    written = run_extraction(parse_args(argv))
    print(f"Taobao mobile screenshot session built: manifest={written.manifest_csv}")


if __name__ == "__main__":
    main()
