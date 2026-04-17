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


core = importlib.import_module("scripts.pinduoduo.03_recover_listings_from_screens_ocr_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Recover Pinduoduo listing raw rows from saved screenshots via OCR")
    parser.add_argument("--session-root", type=Path, required=True, help="Existing listing capture session directory")
    parser.add_argument("--output-dir", type=Path, default=None, help="OCR recovery output directory")
    parser.add_argument("--min-confidence", type=float, default=0.5, help="Minimum OCR confidence to keep")
    parser.add_argument("--max-screens", type=int, default=None, help="Limit screens for a quick probe")
    return parser.parse_args(argv)


def default_output_dir(session_root: Path) -> Path:
    session_root = Path(session_root)
    return session_root.parent.parent / "ocr_recovered" / session_root.name


def create_ocr_engine():
    try:
        from rapidocr_onnxruntime import RapidOCR
    except ModuleNotFoundError as exc:
        raise SystemExit("OCR dependency is missing. Run: uv sync") from exc
    return RapidOCR()


def run_ocr_image(engine: object, image_path: Path):
    result, _ = engine(str(image_path))
    return result or []


def _capture_time_text() -> str:
    try:
        tz = ZoneInfo("Asia/Shanghai")
    except Exception:
        tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def _read_metadata(session_root: Path) -> dict[str, object]:
    metadata_path = session_root / "metadata.json"
    if not metadata_path.exists():
        raise FileNotFoundError(f"Missing session metadata: {metadata_path}")
    return json.loads(metadata_path.read_text(encoding="utf-8"))


def _screen_images(session_root: Path, max_screens: int | None) -> list[tuple[int, Path]]:
    images: list[tuple[int, Path]] = []
    for screen_dir in sorted((session_root / "screens").glob("*")):
        if not screen_dir.is_dir() or not screen_dir.name.isdigit():
            continue
        image_path = screen_dir / "screen.png"
        if image_path.exists():
            images.append((int(screen_dir.name), image_path))
    if max_screens is not None:
        return images[:max_screens]
    return images


def _write_screen_ocr_text(output_dir: Path, screen_index: int, blocks: list[object]) -> str:
    relative_path = Path("screens") / f"{screen_index:04d}" / "ocr.txt"
    text_path = output_dir / relative_path
    text_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [getattr(block, "text") for block in blocks if getattr(block, "text", "")]
    text_path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
    return relative_path.as_posix()


def run_recovery(args: argparse.Namespace):
    session_root = Path(args.session_root)
    output_dir = Path(args.output_dir) if args.output_dir is not None else default_output_dir(session_root)
    session_metadata = _read_metadata(session_root)
    session_id = str(session_metadata.get("session_id") or session_root.name)
    brand_slug = str(session_metadata["brand_slug"])
    search_keyword = str(session_metadata["search_keyword"])
    engine = create_ocr_engine()

    all_blocks: list[object] = []
    all_cards: list[dict[str, object]] = []
    for screen_index, image_path in _screen_images(session_root, args.max_screens):
        ocr_result = run_ocr_image(engine, image_path)
        blocks = core.ocr_result_to_blocks(
            screen_index=screen_index,
            ocr_result=ocr_result,
            min_confidence=float(args.min_confidence),
            screenshot_path=str(image_path),
        )
        ocr_path = _write_screen_ocr_text(output_dir, screen_index, blocks)
        cards = core.extract_listing_cards_from_ocr_blocks(
            blocks,
            brand_slug=brand_slug,
            search_keyword=search_keyword,
            session_id=session_id,
            screen_index=screen_index,
            screenshot_path=str(image_path),
            ocr_path=ocr_path,
            capture_time=_capture_time_text(),
        )
        all_blocks.extend(blocks)
        all_cards.extend(cards)
        print(f"screen {screen_index:04d}: ocr_blocks={len(blocks)}, cards={len(cards)}")

    return core.write_recovery_outputs(
        output_dir=output_dir,
        ocr_blocks=all_blocks,
        cards=all_cards,
        metadata={
            "source_session_id": session_id,
            "source_session_root": str(session_root),
            "brand_slug": brand_slug,
            "search_keyword": search_keyword,
            "ocr_engine": "rapidocr_onnxruntime",
            "min_confidence": float(args.min_confidence),
            "screen_count": len(_screen_images(session_root, args.max_screens)),
            "card_count": len(all_cards),
        },
    )


def main() -> None:
    written = run_recovery(parse_args())
    print(f"OCR recovery complete: raw={written.raw_csv}, blocks={written.blocks_csv}")


if __name__ == "__main__":
    main()
