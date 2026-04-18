from __future__ import annotations

import argparse
import importlib
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


from scripts.pinduoduo._adb import AdbConfig, check_device_online, connect_device, resolve_adb_path
from scripts.pinduoduo._page_capture import capture_current_page, create_page_capture_session


core = importlib.import_module("scripts.pinduoduo.06_capture_comments_manual_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Capture current Pinduoduo visible comments manually")
    parser.add_argument("--brand-slug", required=True, help="Brand slug, for example tengzhou_malingshu")
    parser.add_argument("--target-id", required=True, help="Detail target id from pinduoduo_detail_targets.csv")
    parser.add_argument("--device", required=True, help="ADB device id, for example 127.0.0.1:16384")
    parser.add_argument("--adb-path", type=Path, default=None, help="Optional adb executable path")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT, help="Repository root path")
    parser.add_argument("--notes", default="", help="Optional capture notes")
    return parser.parse_args(argv)


def _ensure_device(config: AdbConfig) -> None:
    if check_device_online(config):
        return
    connect_device(config)
    if check_device_online(config):
        return
    raise SystemExit("设备不在线，请确认模拟器/真机和 adb 连接正常后再试。")


def run(args: argparse.Namespace) -> tuple[Path, Path]:
    adb_path = resolve_adb_path(args.adb_path)
    config = AdbConfig(adb_path=adb_path, device=args.device)
    _ensure_device(config)

    session = create_page_capture_session(
        repo_root=Path(args.repo_root),
        brand_slug=args.brand_slug,
        stage_name="comments",
        session_kind="comments",
        device=args.device,
        adb_path=str(adb_path),
    )
    captured = capture_current_page(config, session, capture_index=1)
    rows = core.build_comment_rows(
        target_id=args.target_id,
        brand_slug=args.brand_slug,
        session=session,
        captured=captured,
        notes=args.notes,
    )
    session_path, brand_path = core.write_comment_rows(session.session_csv_path, session.brand_raw_csv_path, rows)
    print(
        "拼多多评论页采集完成："
        f"target_id={args.target_id}，"
        f"comments={len(rows)}，"
        f"session={session.session_id}，"
        f"session_raw={session_path}，"
        f"brand_raw={brand_path}"
    )
    return session_path, brand_path


def main(argv: list[str] | None = None) -> None:
    run(parse_args(argv))


if __name__ == "__main__":
    main()
