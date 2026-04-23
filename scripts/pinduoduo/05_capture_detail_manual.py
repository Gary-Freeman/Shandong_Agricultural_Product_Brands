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


core = importlib.import_module("scripts.pinduoduo.05_capture_detail_manual_core")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Capture current Pinduoduo detail page manually")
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


def capture_one_detail_screen(
    *,
    session,
    config: AdbConfig,
    target_id: str,
    brand_slug: str,
    capture_index: int,
    notes: str = "",
) -> tuple[Path, Path]:
    captured = capture_current_page(config, session, capture_index=capture_index, allow_xml_failure=True)
    row_notes = notes
    if captured.xml_error:
        row_notes = f"{notes}; xml_dump_failed: {captured.xml_error}".strip("; ")
    row = core.build_detail_row(
        target_id=target_id,
        brand_slug=brand_slug,
        session=session,
        captured=captured,
        notes=row_notes,
    )
    return core.write_detail_rows(session, [row])


def run_interactive(args: argparse.Namespace) -> tuple[Path, Path] | None:
    adb_path = resolve_adb_path(args.adb_path)
    config = AdbConfig(adb_path=adb_path, device=args.device)
    _ensure_device(config)

    session = create_page_capture_session(
        repo_root=Path(args.repo_root),
        brand_slug=args.brand_slug,
        stage_name="details",
        session_kind="detail",
        device=args.device,
        adb_path=str(adb_path),
    )
    print(
        "请确认模拟器已停留在拼多多商品详情页。"
        "按 Enter 采当前屏；手动下滑后继续按 Enter；输入 q 结束。"
        f" session={session.session_id}"
    )

    capture_index = 1
    last_paths: tuple[Path, Path] | None = None
    while True:
        command = input(f"[detail screen {capture_index}] Enter=采集，q=结束 > ").strip().lower()
        if command in {"q", "quit", "exit"}:
            break
        session_path, brand_path = capture_one_detail_screen(
            session=session,
            config=config,
            target_id=args.target_id,
            brand_slug=args.brand_slug,
            capture_index=capture_index,
            notes=args.notes,
        )
        last_paths = (session_path, brand_path)
        print(
            "本屏采集完成："
            f"target_id={args.target_id}，"
            f"capture_index={capture_index}，"
            f"session_raw={session_path}，"
            f"brand_raw={brand_path}"
        )
        capture_index += 1

    print(f"详情页采集结束：session={session.session_id}，已采集 {capture_index - 1} 屏。")
    return last_paths


def run(args: argparse.Namespace) -> tuple[Path, Path] | None:
    return run_interactive(args)


def main(argv: list[str] | None = None) -> None:
    run(parse_args(argv))


if __name__ == "__main__":
    main()
