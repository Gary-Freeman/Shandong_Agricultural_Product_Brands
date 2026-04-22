from __future__ import annotations

import argparse
import csv
import json
import re
import shutil
from dataclasses import dataclass
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SCREENSHOT_NAME_RE = re.compile(
    r"^(?P<sample_group>\d{2})_(?P<page_type>detail|comment)_(?P<capture_index>\d{2})\.jpg$",
    re.IGNORECASE,
)
PAGE_ORDER = {"detail": 0, "comment": 1}
MANIFEST_COLUMNS = [
    "sample_group",
    "page_type",
    "capture_index",
    "file_name",
    "relative_path",
    "brand_slug",
    "brand_name",
    "platform",
    "capture_method",
    "source_batch",
    "notes",
]
DEFAULT_BRAND_NAME = "\u7ae0\u4e18\u5927\u8471"


@dataclass(frozen=True)
class ScreenshotRecord:
    sample_group: str
    page_type: str
    capture_index: str
    file_name: str
    source_path: Path
    relative_path: str


@dataclass(frozen=True)
class ArchiveResult:
    session_dir: Path
    screenshot_dir: Path
    metadata_path: Path
    manifest_path: Path
    copied_count: int
    group_count: int
    manifest_count: int


def default_source_dir(repo_root: Path) -> Path:
    return Path(repo_root) / DEFAULT_BRAND_NAME


def default_session_dir(repo_root: Path, brand_slug: str, session_id: str) -> Path:
    return (
        Path(repo_root)
        / "data"
        / "brands"
        / brand_slug
        / "pipelines"
        / "taobao"
        / "manual_screenshots"
        / "01_raw"
        / "sessions"
        / session_id
    )


def parse_screenshot_name(path: Path) -> ScreenshotRecord | None:
    match = SCREENSHOT_NAME_RE.match(path.name)
    if match is None:
        return None

    page_type = match.group("page_type").lower()
    return ScreenshotRecord(
        sample_group=match.group("sample_group"),
        page_type=page_type,
        capture_index=match.group("capture_index"),
        file_name=path.name,
        source_path=path,
        relative_path=f"screenshots/{path.name}",
    )


def collect_screenshot_records(source_dir: Path) -> tuple[list[ScreenshotRecord], list[Path]]:
    source_dir = Path(source_dir)
    if not source_dir.is_dir():
        raise FileNotFoundError(f"Source screenshot directory not found: {source_dir}")

    records: list[ScreenshotRecord] = []
    invalid_jpgs: list[Path] = []
    for path in sorted(source_dir.iterdir(), key=lambda item: item.name):
        if not path.is_file() or path.suffix.lower() != ".jpg":
            continue
        record = parse_screenshot_name(path)
        if record is None:
            invalid_jpgs.append(path)
            continue
        records.append(record)

    records.sort(key=lambda record: (record.sample_group, PAGE_ORDER[record.page_type], record.capture_index))
    invalid_jpgs.sort(key=lambda path: path.name)
    return records, invalid_jpgs


def missing_pairs_by_group(records: list[ScreenshotRecord]) -> dict[str, list[str]]:
    pages_by_group: dict[str, set[str]] = {}
    for record in records:
        pages_by_group.setdefault(record.sample_group, set()).add(record.page_type)

    missing: dict[str, list[str]] = {}
    for sample_group, pages in sorted(pages_by_group.items()):
        missing_pages = [page for page in ("detail", "comment") if page not in pages]
        if missing_pages:
            missing[sample_group] = missing_pages
    return missing


def note_for_record(record: ScreenshotRecord, missing_pairs: dict[str, list[str]]) -> str:
    missing_pages = missing_pairs.get(record.sample_group, [])
    return "; ".join(f"missing_{page}" for page in missing_pages)


def manifest_rows(
    records: list[ScreenshotRecord],
    *,
    brand_slug: str,
    brand_name: str,
    session_id: str,
    missing_pairs: dict[str, list[str]],
) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for record in records:
        rows.append(
            {
                "sample_group": record.sample_group,
                "page_type": record.page_type,
                "capture_index": record.capture_index,
                "file_name": record.file_name,
                "relative_path": record.relative_path,
                "brand_slug": brand_slug,
                "brand_name": brand_name,
                "platform": "taobao",
                "capture_method": "manual_screenshot",
                "source_batch": session_id,
                "notes": note_for_record(record, missing_pairs),
            }
        )
    return rows


def write_manifest(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=MANIFEST_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def write_metadata(
    path: Path,
    *,
    brand_slug: str,
    brand_name: str,
    session_id: str,
    source_dir: Path,
    records: list[ScreenshotRecord],
    invalid_jpgs: list[Path],
    missing_pairs: dict[str, list[str]],
) -> None:
    metadata = {
        "brand_slug": brand_slug,
        "brand_name": brand_name,
        "platform": "taobao",
        "stage_name": "manual_screenshots",
        "session_kind": "taobao_search_filtered_manual_screenshots",
        "session_id": session_id,
        "capture_method": "manual_screenshot",
        "sample_group_count": len({record.sample_group for record in records}),
        "screenshot_file_count": len(records),
        "expected_pages_per_group": ["detail", "comment"],
        "source_directory": str(source_dir),
        "relationship_to_existing_data": "new_independent_sample_not_linked_to_existing_targets",
        "invalid_jpg_files": [path.name for path in invalid_jpgs],
        "missing_pairs": missing_pairs,
        "notes": "Screenshots are independent from existing Taobao listing and comment target tables.",
    }
    path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def copy_screenshots(records: list[ScreenshotRecord], screenshot_dir: Path) -> None:
    screenshot_dir.mkdir(parents=True, exist_ok=True)
    for record in records:
        shutil.copy2(record.source_path, screenshot_dir / record.file_name)


def run(args: argparse.Namespace) -> ArchiveResult:
    repo_root = Path(args.repo_root)
    source_dir = Path(args.source_dir) if args.source_dir is not None else default_source_dir(repo_root)
    session_dir = (
        Path(args.output_dir)
        if args.output_dir is not None
        else default_session_dir(repo_root, args.brand_slug, args.session_id)
    )

    if session_dir.exists() and not args.overwrite:
        raise FileExistsError(f"Target session directory already exists: {session_dir}")

    records, invalid_jpgs = collect_screenshot_records(source_dir)
    if not records:
        raise ValueError(f"No matching screenshot files found in: {source_dir}")

    screenshot_dir = session_dir / "screenshots"
    metadata_path = session_dir / "metadata.json"
    manifest_path = session_dir / "screenshot_manifest.csv"
    missing_pairs = missing_pairs_by_group(records)
    rows = manifest_rows(
        records,
        brand_slug=args.brand_slug,
        brand_name=args.brand_name,
        session_id=args.session_id,
        missing_pairs=missing_pairs,
    )

    session_dir.mkdir(parents=True, exist_ok=True)
    copy_screenshots(records, screenshot_dir)
    write_manifest(manifest_path, rows)
    write_metadata(
        metadata_path,
        brand_slug=args.brand_slug,
        brand_name=args.brand_name,
        session_id=args.session_id,
        source_dir=source_dir,
        records=records,
        invalid_jpgs=invalid_jpgs,
        missing_pairs=missing_pairs,
    )

    return ArchiveResult(
        session_dir=session_dir,
        screenshot_dir=screenshot_dir,
        metadata_path=metadata_path,
        manifest_path=manifest_path,
        copied_count=len(records),
        group_count=len({record.sample_group for record in records}),
        manifest_count=len(rows),
    )


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Archive manually captured Taobao detail/comment screenshots.")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Repository root path")
    parser.add_argument("--source-dir", type=Path, default=None, help="Source directory containing named JPG files")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Target session directory. Defaults under data/brands/<brand_slug>/pipelines/taobao/manual_screenshots.",
    )
    parser.add_argument("--brand-slug", default="zhangqiu_dacong", help="Brand slug")
    parser.add_argument("--brand-name", default=DEFAULT_BRAND_NAME, help="Brand display name")
    parser.add_argument("--session-id", default="20260422_taobao_search_filtered", help="Manual screenshot session ID")
    parser.add_argument("--overwrite", action="store_true", help="Allow writing into an existing session directory")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    result = run(parse_args(argv))
    print(
        "Archived manual screenshots: "
        f"groups={result.group_count} "
        f"files={result.copied_count} "
        f"manifest_rows={result.manifest_count} "
        f"session_dir={result.session_dir}"
    )


if __name__ == "__main__":
    main()
