from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.pinduoduo._adb import (
    AdbConfig,
    capture_screenshot,
    check_device_online,
    dump_window_xml,
    resolve_adb_path,
)
from scripts.pinduoduo._listing_session import (
    ListingCaptureSession,
    create_session,
    screen_dir,
    write_brand_raw_csv,
    write_screen_text_nodes,
    write_session_rows,
)
from scripts.pinduoduo._xml_parser import extract_listing_cards, extract_text_nodes


DEFAULT_DEVICE = "127.0.0.1:16384"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pinduoduo manual listing capture CLI")
    parser.add_argument("--brand-slug", required=True, help="Brand slug, for example zhangqiu_dacong")
    parser.add_argument("--search-keyword", required=True, help="Search keyword, for example \u7ae0\u4e18\u5927\u8471")
    parser.add_argument("--repo-root", type=Path, default=Path("."), help="Repository root path")
    parser.add_argument("--device", default=DEFAULT_DEVICE, help="ADB device id")
    parser.add_argument("--adb-path", type=Path, default=None, help="Path to adb executable")
    return parser.parse_args(argv)


def _capture_time_text() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def capture_one_screen(
    *,
    session: ListingCaptureSession,
    adb_config: AdbConfig,
    screen_index: int,
) -> int:
    directory = screen_dir(session, screen_index)
    directory.mkdir(parents=True, exist_ok=True)

    screenshot_path = directory / "screen.png"
    xml_path = directory / "window.xml"

    capture_screenshot(adb_config, screenshot_path)
    dump_window_xml(adb_config, xml_path)

    xml_text = xml_path.read_text(encoding="utf-8")
    nodes = extract_text_nodes(xml_text)
    write_screen_text_nodes(session, screen_index=screen_index, nodes=nodes)

    cards = extract_listing_cards(
        nodes,
        brand_slug=session.brand_slug,
        search_keyword=session.search_keyword,
        session_id=session.session_id,
        screen_index=screen_index,
        screenshot_path=str(screenshot_path),
        xml_path=str(xml_path),
        capture_time=_capture_time_text(),
        ocr_path="",
    )
    write_session_rows(session, cards)
    write_brand_raw_csv(session, cards)
    return len(cards)


def run_interactive(args: argparse.Namespace) -> None:
    adb_path = resolve_adb_path(args.adb_path)
    adb_config = AdbConfig(adb_path=adb_path, device=args.device)
    if not check_device_online(adb_config):
        raise SystemExit("设备不在线，请确认模拟器和 adb 连接正常后再试。")

    session = create_session(
        repo_root=Path(args.repo_root),
        brand_slug=args.brand_slug,
        search_keyword=args.search_keyword,
        device=args.device,
        adb_path=str(adb_path),
    )

    print("确认模拟器已停留在拼多多商品列表页；按 Enter 采集当前屏，输入 q 结束")
    screen_index = 1
    while True:
        user_input = input("> ").strip()
        if user_input.lower() == "q":
            print(f"采集已结束，session_id={session.session_id}，路径={session.root}")
            return
        if user_input:
            print("直接按 Enter 采集当前屏，输入 q 结束")
            continue

        count = capture_one_screen(session=session, adb_config=adb_config, screen_index=screen_index)
        print(f"本屏解析出 {count} 条商品候选，请手动滚动到下一屏")
        screen_index += 1


def main() -> None:
    args = parse_args()
    run_interactive(args)


if __name__ == "__main__":
    main()
