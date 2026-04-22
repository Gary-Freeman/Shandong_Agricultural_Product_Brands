# Zhangqiu Taobao Manual Screenshots Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Archive the independent `章丘大葱/` Taobao detail/comment screenshots into the brand data structure with metadata and a manifest, without touching existing listing, target, registry, or master data.

**Architecture:** Add one focused Taobao archival CLI with pure functions for filename parsing, pair validation, copying, metadata writing, and manifest writing. Keep the 751 MB screenshot JPG evidence local-only by ignoring the copied JPG files in Git, while leaving `metadata.json` and `screenshot_manifest.csv` trackable.

**Tech Stack:** Python 3.11 standard library (`argparse`, `csv`, `json`, `pathlib`, `re`, `shutil`, `dataclasses`), `pytest`, PowerShell verification commands.

---

## File Structure

- Create: `scripts/taobao/04_archive_manual_screenshots.py`
  - Responsibility: archive a directory of manually named Taobao screenshots into `data/brands/<brand_slug>/pipelines/taobao/manual_screenshots/01_raw/sessions/<session_id>/`.
  - Interface: callable `run(args)` for tests and CLI `main(argv)`.
  - Inputs: source directory, brand slug/name, session ID, optional output directory.
  - Outputs: copied JPG screenshots, `metadata.json`, `screenshot_manifest.csv`.

- Create: `tests/taobao/test_archive_manual_screenshots.py`
  - Responsibility: verify filename parsing, copy behavior, manifest/metadata contents, missing-pair notes, and overwrite protection.

- Modify: `.gitignore`
  - Responsibility: keep large copied Taobao manual screenshot JPGs out of Git, matching the existing treatment of Pinduoduo screenshot evidence.

- Create by running the script: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json`
  - Responsibility: batch-level provenance for this independent screenshot sample.

- Create by running the script: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv`
  - Responsibility: screenshot-level index for 80 files across 40 sample groups.

- Create by running the script, ignored by Git: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshots/*.jpg`
  - Responsibility: local raw evidence files copied from root `章丘大葱/`.

---

### Task 1: Add Failing Tests For The Archival CLI

**Files:**
- Create: `tests/taobao/test_archive_manual_screenshots.py`

- [ ] **Step 1: Create the test file**

Create `tests/taobao/test_archive_manual_screenshots.py` with this content:

```python
from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/04_archive_manual_screenshots.py"


def load_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.archive_manual_screenshots", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_fake_jpg(path: Path, marker: bytes = b"fake-jpg") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(marker)


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def archive_args(
    *,
    repo_root: Path,
    source_dir: Path,
    output_dir: Path | None = None,
    overwrite: bool = False,
) -> SimpleNamespace:
    return SimpleNamespace(
        repo_root=repo_root,
        source_dir=source_dir,
        output_dir=output_dir,
        brand_slug="zhangqiu_dacong",
        brand_name="章丘大葱",
        session_id="20260422_taobao_search_filtered",
        overwrite=overwrite,
    )


def test_collect_screenshot_records_parses_expected_names_and_lists_invalid_jpgs(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / "章丘大葱"
    write_fake_jpg(source_dir / "01_detail_01.jpg")
    write_fake_jpg(source_dir / "01_comment_01.jpg")
    write_fake_jpg(source_dir / "bad_name.jpg")
    (source_dir / "章丘大葱.py").write_text("print('helper')", encoding="utf-8")

    records, invalid_jpgs = module.collect_screenshot_records(source_dir)

    assert [record.file_name for record in records] == ["01_detail_01.jpg", "01_comment_01.jpg"]
    assert [path.name for path in invalid_jpgs] == ["bad_name.jpg"]
    assert records[0].sample_group == "01"
    assert records[0].page_type == "detail"
    assert records[0].relative_path == "screenshots/01_detail_01.jpg"


def test_archive_writes_metadata_manifest_and_copies_only_matching_jpgs(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / "章丘大葱"
    for group in ("01", "02"):
        write_fake_jpg(source_dir / f"{group}_detail_01.jpg", marker=f"{group}-detail".encode())
        write_fake_jpg(source_dir / f"{group}_comment_01.jpg", marker=f"{group}-comment".encode())
    write_fake_jpg(source_dir / "ignore_me.jpg")
    (source_dir / "章丘大葱.py").write_text("print('helper')", encoding="utf-8")

    result = module.run(archive_args(repo_root=tmp_path, source_dir=source_dir))

    assert result.group_count == 2
    assert result.copied_count == 4
    assert result.manifest_count == 4
    assert result.session_dir == (
        tmp_path
        / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered"
    )
    assert (result.screenshot_dir / "01_detail_01.jpg").read_bytes() == b"01-detail"
    assert not (result.screenshot_dir / "ignore_me.jpg").exists()
    assert (source_dir / "01_detail_01.jpg").exists()
    assert (source_dir / "章丘大葱.py").exists()

    metadata = json.loads(result.metadata_path.read_text(encoding="utf-8"))
    assert metadata["brand_slug"] == "zhangqiu_dacong"
    assert metadata["brand_name"] == "章丘大葱"
    assert metadata["platform"] == "taobao"
    assert metadata["capture_method"] == "manual_screenshot"
    assert metadata["sample_group_count"] == 2
    assert metadata["screenshot_file_count"] == 4
    assert metadata["invalid_jpg_files"] == ["ignore_me.jpg"]
    assert metadata["relationship_to_existing_data"] == "new_independent_sample_not_linked_to_existing_targets"

    manifest_rows = read_manifest(result.manifest_path)
    assert [row["sample_group"] for row in manifest_rows] == ["01", "01", "02", "02"]
    assert [row["page_type"] for row in manifest_rows] == ["detail", "comment", "detail", "comment"]
    assert manifest_rows[0]["relative_path"] == "screenshots/01_detail_01.jpg"
    assert manifest_rows[0]["brand_name"] == "章丘大葱"
    assert manifest_rows[0]["notes"] == ""


def test_archive_marks_missing_pair_in_manifest_notes(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / "章丘大葱"
    write_fake_jpg(source_dir / "03_detail_01.jpg")

    result = module.run(archive_args(repo_root=tmp_path, source_dir=source_dir))

    manifest_rows = read_manifest(result.manifest_path)
    assert len(manifest_rows) == 1
    assert manifest_rows[0]["sample_group"] == "03"
    assert manifest_rows[0]["page_type"] == "detail"
    assert manifest_rows[0]["notes"] == "missing_comment"
    metadata = json.loads(result.metadata_path.read_text(encoding="utf-8"))
    assert metadata["missing_pairs"] == {"03": ["comment"]}


def test_archive_refuses_existing_session_without_overwrite(tmp_path: Path) -> None:
    module = load_module()
    source_dir = tmp_path / "章丘大葱"
    write_fake_jpg(source_dir / "01_detail_01.jpg")
    write_fake_jpg(source_dir / "01_comment_01.jpg")
    session_dir = (
        tmp_path
        / "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered"
    )
    session_dir.mkdir(parents=True)

    with pytest.raises(FileExistsError, match="already exists"):
        module.run(archive_args(repo_root=tmp_path, source_dir=source_dir))
```

- [ ] **Step 2: Run the new tests and confirm they fail because the script does not exist yet**

Run:

```powershell
uv run pytest tests/taobao/test_archive_manual_screenshots.py -v
```

Expected result:

```text
FAILED tests/taobao/test_archive_manual_screenshots.py::test_collect_screenshot_records_parses_expected_names_and_lists_invalid_jpgs
FAILED tests/taobao/test_archive_manual_screenshots.py::test_archive_writes_metadata_manifest_and_copies_only_matching_jpgs
FAILED tests/taobao/test_archive_manual_screenshots.py::test_archive_marks_missing_pair_in_manifest_notes
FAILED tests/taobao/test_archive_manual_screenshots.py::test_archive_refuses_existing_session_without_overwrite
```

The failure reason should be `FileNotFoundError` for `scripts/taobao/04_archive_manual_screenshots.py`.

---

### Task 2: Implement The Archival CLI

**Files:**
- Create: `scripts/taobao/04_archive_manual_screenshots.py`

- [ ] **Step 1: Create the script**

Create `scripts/taobao/04_archive_manual_screenshots.py` with this content:

```python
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
    return Path(repo_root) / "章丘大葱"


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
    parser.add_argument("--brand-name", default="章丘大葱", help="Brand display name")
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
```

- [ ] **Step 2: Run the focused tests**

Run:

```powershell
uv run pytest tests/taobao/test_archive_manual_screenshots.py -v
```

Expected result:

```text
4 passed
```

- [ ] **Step 3: Commit the script and tests**

Run:

```powershell
git add -- scripts/taobao/04_archive_manual_screenshots.py tests/taobao/test_archive_manual_screenshots.py
git commit -m "feat: add taobao manual screenshot archive script"
```

Expected result:

```text
2 files changed
```

---

### Task 3: Ignore Large Copied Taobao Screenshot JPGs

**Files:**
- Modify: `.gitignore`

- [ ] **Step 1: Add the Taobao manual screenshot ignore rule**

Append these lines to `.gitignore` after the existing Pinduoduo screenshot evidence rules:

```gitignore

# Large local screenshot evidence from Taobao manual capture sessions
data/brands/*/pipelines/taobao/manual_screenshots/01_raw/sessions/*/screenshots/*.jpg
```

- [ ] **Step 2: Verify the ignore rule syntax**

Run:

```powershell
git check-ignore -v "data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshots/01_detail_01.jpg"
```

Expected result includes:

```text
.gitignore
data/brands/*/pipelines/taobao/manual_screenshots/01_raw/sessions/*/screenshots/*.jpg
```

- [ ] **Step 3: Commit the ignore rule**

Run:

```powershell
git add -- .gitignore
git commit -m "chore: ignore taobao manual screenshot jpg evidence"
```

Expected result:

```text
1 file changed
```

---

### Task 4: Archive The Actual `章丘大葱/` Screenshot Batch

**Files:**
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json`
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv`
- Create ignored files: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshots/*.jpg`

- [ ] **Step 1: Preflight the source screenshot count**

Run:

```powershell
(Get-ChildItem -LiteralPath '章丘大葱' -Filter '*.jpg' | Measure-Object).Count
```

Expected result:

```text
80
```

- [ ] **Step 2: Preflight the total source JPG size**

Run:

```powershell
(Get-ChildItem -LiteralPath '章丘大葱' -Filter '*.jpg' | Measure-Object -Property Length -Sum).Sum
```

Expected result:

```text
751192899
```

- [ ] **Step 3: Ensure the target session does not already exist**

Run:

```powershell
Test-Path -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered'
```

Expected result:

```text
False
```

If the result is `True`, stop and inspect the existing directory before deciding whether to rerun with `--overwrite` or create a new session ID.

- [ ] **Step 4: Run the archive command**

Run:

```powershell
uv run python scripts/taobao/04_archive_manual_screenshots.py `
  --repo-root . `
  --source-dir '章丘大葱' `
  --brand-slug zhangqiu_dacong `
  --brand-name '章丘大葱' `
  --session-id 20260422_taobao_search_filtered
```

Expected result:

```text
Archived manual screenshots: groups=40 files=80 manifest_rows=80 session_dir=data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered
```

---

### Task 5: Verify The Archived Data And Old Data Boundaries

**Files:**
- Read: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json`
- Read: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv`
- Read: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshots/*.jpg`
- Read status only: `data/master/brands_master.csv`
- Read status only: `data/master/product_id_registry.csv`
- Read status only: `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`

- [ ] **Step 1: Verify copied JPG count**

Run:

```powershell
(Get-ChildItem -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered\screenshots' -Filter '*.jpg' | Measure-Object).Count
```

Expected result:

```text
80
```

- [ ] **Step 2: Verify manifest row count and group count**

Run:

```powershell
$manifest = Import-Csv -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered\screenshot_manifest.csv'
"rows=$($manifest.Count)"
"groups=$(($manifest | Group-Object sample_group).Count)"
"detail=$(($manifest | Where-Object { $_.page_type -eq 'detail' }).Count)"
"comment=$(($manifest | Where-Object { $_.page_type -eq 'comment' }).Count)"
```

Expected result:

```text
rows=80
groups=40
detail=40
comment=40
```

- [ ] **Step 3: Verify every group has detail and comment**

Run:

```powershell
$manifest = Import-Csv -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered\screenshot_manifest.csv'
$badGroups = $manifest | Group-Object sample_group | Where-Object {
  ($_.Group | Where-Object { $_.page_type -eq 'detail' }).Count -ne 1 -or
  ($_.Group | Where-Object { $_.page_type -eq 'comment' }).Count -ne 1
}
$badGroups.Count
```

Expected result:

```text
0
```

- [ ] **Step 4: Verify metadata core fields**

Run:

```powershell
$metadata = Get-Content -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered\metadata.json' -Encoding UTF8 | ConvertFrom-Json
"brand_slug=$($metadata.brand_slug)"
"brand_name=$($metadata.brand_name)"
"platform=$($metadata.platform)"
"groups=$($metadata.sample_group_count)"
"files=$($metadata.screenshot_file_count)"
"relationship=$($metadata.relationship_to_existing_data)"
"missing_pairs=$($metadata.missing_pairs.PSObject.Properties.Count)"
```

Expected result:

```text
brand_slug=zhangqiu_dacong
brand_name=章丘大葱
platform=taobao
groups=40
files=80
relationship=new_independent_sample_not_linked_to_existing_targets
missing_pairs=0
```

- [ ] **Step 5: Verify old data files were not modified by this work**

Run:

```powershell
git status --short -- `
  data/master/brands_master.csv `
  data/master/product_id_registry.csv `
  data/brands/zhangqiu_dacong/pipelines/taobao/listings `
  data/brands/zhangqiu_dacong/pipelines/taobao/comments
```

Expected result:

```text

```

There should be no output for these paths.

- [ ] **Step 6: Verify copied JPG files are ignored by Git while metadata and manifest remain visible**

Run:

```powershell
git status --short -- data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots
```

Expected result:

```text
?? data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json
?? data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv
```

The `screenshots/*.jpg` files should not appear.

---

### Task 6: Commit Trackable Archive Metadata

**Files:**
- Add: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json`
- Add: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv`

- [ ] **Step 1: Stage only metadata and manifest**

Run:

```powershell
git add -- `
  data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json `
  data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv
```

- [ ] **Step 2: Confirm no JPG screenshots are staged**

Run:

```powershell
git diff --cached --name-only | rg "manual_screenshots|\\.jpg$"
```

Expected result:

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv
```

- [ ] **Step 3: Commit metadata and manifest**

Run:

```powershell
git commit -m "data: add zhangqiu taobao manual screenshot manifest"
```

Expected result:

```text
2 files changed
```

---

### Task 7: Final Verification

**Files:**
- Read status: whole repository
- Read latest commit summary

- [ ] **Step 1: Run focused tests again**

Run:

```powershell
uv run pytest tests/taobao/test_archive_manual_screenshots.py -v
```

Expected result:

```text
4 passed
```

- [ ] **Step 2: Run repository-level test subset affected by Taobao scripts**

Run:

```powershell
uv run pytest tests/taobao -v
```

Expected result:

```text
passed
```

The exact number of passing tests may differ as the suite evolves, but there must be no failures or errors.

- [ ] **Step 3: Confirm the latest commits touched only the intended code/config/data files**

Run:

```powershell
git show --stat --oneline --name-only HEAD
git status --short -- scripts/taobao/04_archive_manual_screenshots.py tests/taobao/test_archive_manual_screenshots.py .gitignore data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots
```

Expected result:

```text
```

The second command should have no output after the planned commits.

- [ ] **Step 4: Confirm unrelated pre-existing worktree changes remain uncommitted and untouched**

Run:

```powershell
git status --short
```

Expected result:

```text
 M data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw/pinduoduo_detail_raw.csv
 M data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/02_extract/pinduoduo_detail_session_summary.csv
?? .vscode/
?? data/brands/boshan_mihoutao/logs/
?? data/brands/boshan_mihoutao/studies/
?? data/brands/huangdao_lanmei/logs/
?? data/brands/huangdao_lanmei/studies/
?? data/brands/laiwu_heizhu/logs/
?? data/brands/laiwu_heizhu/studies/
?? data/brands/tengzhou_malingshu/logs/
?? data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw/sessions/
?? data/brands/tengzhou_malingshu/studies/
?? data/brands/yicheng_shiliu/logs/
?? data/brands/yicheng_shiliu/studies/
?? data/brands/zhangqiu_dacong/logs/
?? data/brands/zhangqiu_dacong/studies/.gitkeep
?? "章丘大葱/"
```

The exact expansion of the Tengzhou session directories may be longer than shown here. The important condition is that the planned Taobao script, tests, `.gitignore`, metadata, and manifest are committed, while unrelated pre-existing worktree changes are not included in those commits.

---

## Spec Coverage Self-Review

- Independent new sample: Task 4 archives from root `章丘大葱/` into `manual_screenshots`, and Task 5 verifies no old listing/comment/master paths changed.
- Existing data separation: Task 5 Step 5 checks old master, registry, listings, and comments paths for no modifications.
- Manifest-only indexing: Task 2 writes file-level manifest rows only; no OCR or product field extraction is implemented.
- Metadata provenance: Task 2 writes `metadata.json` with `relationship_to_existing_data`.
- Original source preservation: Task 1 and Task 2 use `shutil.copy2`, and Task 1 asserts the source file remains.
- Large evidence handling: Task 3 ignores copied JPGs while Task 6 commits only metadata and manifest.
- Validation: Task 5 checks 80 JPGs, 40 groups, 40 detail rows, 40 comment rows, and zero missing pairs.
