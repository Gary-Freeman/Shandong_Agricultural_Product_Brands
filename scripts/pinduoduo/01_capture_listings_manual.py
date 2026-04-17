import argparse
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import random
import sys
import time


REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from scripts.pinduoduo._adb import (
    AdbConfig,
    AdbError,
    capture_screenshot,
    check_device_online,
    connect_device,
    dump_window_xml,
    resolve_adb_path,
    swipe_up,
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
DEFAULT_BATCH_SCREENS = 6
DEFAULT_SCROLL_DISTANCE = 500
DEFAULT_SCROLL_JITTER = 70
DEFAULT_SCROLL_DURATION_MS = 850
DEFAULT_SETTLE_SECONDS = 5.0
DEFAULT_SETTLE_JITTER_SECONDS = 3.0
DEFAULT_MICRO_SCROLL_DISTANCE = 100
DEFAULT_MICRO_SCROLL_JITTER = 40
DEFAULT_MICRO_SCROLL_PROBABILITY = 0.6
DEFAULT_MICRO_SCROLL_DURATION_MS = 500
DEFAULT_MICRO_SCROLL_DELAY_SECONDS = 2.0


@dataclass(frozen=True, slots=True)
class AutoScrollConfig:
    batch_screens: int
    scroll_distance: int
    scroll_jitter: int
    scroll_duration_ms: int
    settle_seconds: float
    settle_jitter_seconds: float
    micro_scroll_distance: int
    micro_scroll_jitter: int
    micro_scroll_probability: float
    micro_scroll_duration_ms: int
    micro_scroll_delay_seconds: float


def _positive_int(value: str) -> int:
    number = int(value)
    if number <= 0:
        raise argparse.ArgumentTypeError("must be greater than 0")
    return number


def _nonnegative_int(value: str) -> int:
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be 0 or greater")
    return number


def _nonnegative_float(value: str) -> float:
    number = float(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be 0 or greater")
    return number


def _probability(value: str) -> float:
    number = float(value)
    if number < 0 or number > 1:
        raise argparse.ArgumentTypeError("must be between 0 and 1")
    return number


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pinduoduo manual listing capture CLI")
    parser.add_argument("--brand-slug", required=True, help="Brand slug, for example zhangqiu_dacong")
    parser.add_argument("--search-keyword", required=True, help="Search keyword, for example 章丘大葱")
    parser.add_argument("--repo-root", type=Path, default=Path("."), help="Repository root path")
    parser.add_argument("--device", default=DEFAULT_DEVICE, help="ADB device id")
    parser.add_argument("--adb-path", type=Path, default=None, help="Path to adb executable")
    parser.add_argument(
        "--auto-scroll",
        action="store_true",
        help="After manual search, capture a small batch of screens with slow scrolling between captures.",
    )
    parser.add_argument(
        "--batch-screens",
        type=_positive_int,
        default=DEFAULT_BATCH_SCREENS,
        help="Number of screens to capture before pausing for Enter/q in --auto-scroll mode.",
    )
    parser.add_argument(
        "--scroll-distance",
        type=_positive_int,
        default=DEFAULT_SCROLL_DISTANCE,
        help="Base upward swipe distance in pixels for 1080x1920 style layouts.",
    )
    parser.add_argument(
        "--scroll-jitter",
        type=_nonnegative_int,
        default=DEFAULT_SCROLL_JITTER,
        help="Small pixel range added/subtracted from --scroll-distance to avoid getting stuck on the same viewport.",
    )
    parser.add_argument(
        "--scroll-duration-ms",
        type=_positive_int,
        default=DEFAULT_SCROLL_DURATION_MS,
        help="Swipe duration in milliseconds.",
    )
    parser.add_argument(
        "--settle-seconds",
        type=_nonnegative_float,
        default=DEFAULT_SETTLE_SECONDS,
        help="Base wait time after scrolling so the list can finish loading.",
    )
    parser.add_argument(
        "--settle-jitter-seconds",
        type=_nonnegative_float,
        default=DEFAULT_SETTLE_JITTER_SECONDS,
        help="Extra random wait range added after scrolling.",
    )
    parser.add_argument(
        "--micro-scroll-distance",
        type=_positive_int,
        default=DEFAULT_MICRO_SCROLL_DISTANCE,
        help="Optional small follow-up swipe distance in pixels.",
    )
    parser.add_argument(
        "--micro-scroll-jitter",
        type=_nonnegative_int,
        default=DEFAULT_MICRO_SCROLL_JITTER,
        help="Small pixel range added/subtracted from --micro-scroll-distance.",
    )
    parser.add_argument(
        "--micro-scroll-probability",
        type=_probability,
        default=DEFAULT_MICRO_SCROLL_PROBABILITY,
        help="Probability of doing the optional small follow-up swipe.",
    )
    parser.add_argument(
        "--micro-scroll-duration-ms",
        type=_positive_int,
        default=DEFAULT_MICRO_SCROLL_DURATION_MS,
        help="Optional small follow-up swipe duration in milliseconds.",
    )
    parser.add_argument(
        "--micro-scroll-delay-seconds",
        type=_nonnegative_float,
        default=DEFAULT_MICRO_SCROLL_DELAY_SECONDS,
        help="Wait time between the main swipe and optional small follow-up swipe.",
    )
    return parser.parse_args(argv)


def _capture_time_text() -> str:
    tz = timezone(timedelta(hours=8))
    return datetime.now(tz=tz).isoformat(timespec="seconds")


def _auto_scroll_config_from_args(args: argparse.Namespace) -> AutoScrollConfig:
    return AutoScrollConfig(
        batch_screens=int(getattr(args, "batch_screens", DEFAULT_BATCH_SCREENS)),
        scroll_distance=int(getattr(args, "scroll_distance", DEFAULT_SCROLL_DISTANCE)),
        scroll_jitter=int(getattr(args, "scroll_jitter", DEFAULT_SCROLL_JITTER)),
        scroll_duration_ms=int(getattr(args, "scroll_duration_ms", DEFAULT_SCROLL_DURATION_MS)),
        settle_seconds=float(getattr(args, "settle_seconds", DEFAULT_SETTLE_SECONDS)),
        settle_jitter_seconds=float(getattr(args, "settle_jitter_seconds", DEFAULT_SETTLE_JITTER_SECONDS)),
        micro_scroll_distance=int(getattr(args, "micro_scroll_distance", DEFAULT_MICRO_SCROLL_DISTANCE)),
        micro_scroll_jitter=int(getattr(args, "micro_scroll_jitter", DEFAULT_MICRO_SCROLL_JITTER)),
        micro_scroll_probability=float(
            getattr(args, "micro_scroll_probability", DEFAULT_MICRO_SCROLL_PROBABILITY)
        ),
        micro_scroll_duration_ms=int(
            getattr(args, "micro_scroll_duration_ms", DEFAULT_MICRO_SCROLL_DURATION_MS)
        ),
        micro_scroll_delay_seconds=float(
            getattr(args, "micro_scroll_delay_seconds", DEFAULT_MICRO_SCROLL_DELAY_SECONDS)
        ),
    )


def _jittered_int(base: int, jitter: int, rng: random.Random) -> int:
    if jitter <= 0:
        return max(1, base)
    return max(1, base + rng.randint(-jitter, jitter))


def _settle_delay_seconds(base: float, jitter: float, rng: random.Random) -> float:
    if jitter <= 0:
        return max(0.0, base)
    return max(0.0, base + rng.uniform(0, jitter))


def perform_auto_scroll(
    *,
    adb_config: AdbConfig,
    config: AutoScrollConfig,
    rng: random.Random | None = None,
    sleep_fn=time.sleep,
) -> None:
    rng = rng or random.Random()
    distance = _jittered_int(config.scroll_distance, config.scroll_jitter, rng)
    swipe_up(adb_config, distance_px=distance, duration_ms=config.scroll_duration_ms)

    if config.micro_scroll_probability > 0 and rng.random() < config.micro_scroll_probability:
        if config.micro_scroll_delay_seconds > 0:
            sleep_fn(config.micro_scroll_delay_seconds)
        micro_distance = _jittered_int(config.micro_scroll_distance, config.micro_scroll_jitter, rng)
        swipe_up(adb_config, distance_px=micro_distance, duration_ms=config.micro_scroll_duration_ms)

    delay = _settle_delay_seconds(config.settle_seconds, config.settle_jitter_seconds, rng)
    if delay > 0:
        sleep_fn(delay)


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
    text_nodes_path = directory / "ui_text_nodes.csv"
    dump_error_path = directory / "dump_error.txt"

    dump_error_path.unlink(missing_ok=True)
    capture_screenshot(adb_config, screenshot_path)
    try:
        dump_window_xml(adb_config, xml_path)
    except AdbError as exc:
        xml_path.unlink(missing_ok=True)
        text_nodes_path.unlink(missing_ok=True)
        dump_error_path.write_text(f"{exc}\n", encoding="utf-8")
        raise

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


def _print_capture_result(screen_index: int, count: int) -> None:
    print(f"本屏解析出 {count} 条商品候选（第 {screen_index} 屏）。")


def run_interactive(args: argparse.Namespace) -> None:
    adb_path = resolve_adb_path(args.adb_path)
    adb_config = AdbConfig(adb_path=adb_path, device=args.device)
    if not check_device_online(adb_config):
        print(f"ADB device {args.device} is not online; trying adb connect...")
        connect_device(adb_config)
    if not check_device_online(adb_config):
        raise SystemExit("设备不在线，请确认模拟器和 adb 连接正常后再试。")

    session = create_session(
        repo_root=Path(args.repo_root),
        brand_slug=args.brand_slug,
        search_keyword=args.search_keyword,
        device=args.device,
        adb_path=str(adb_path),
    )

    auto_scroll = bool(getattr(args, "auto_scroll", False))
    auto_scroll_config = _auto_scroll_config_from_args(args)
    if auto_scroll:
        print(
            "确认模拟器已停留在拼多多商品列表页；按 Enter 开始一批自动采集，输入 q 结束。"
        )
        print(
            f"每批 {auto_scroll_config.batch_screens} 屏；搜索和是否继续仍由人工控制。"
        )
    else:
        print("确认模拟器已停留在拼多多商品列表页；按 Enter 采集当前屏，输入 q 结束。")

    screen_index = 1
    needs_scroll_before_capture = False
    while True:
        user_input = input("> ").strip()
        if user_input.lower() == "q":
            print(f"采集已结束，session_id={session.session_id}，路径={session.root}")
            return
        if user_input:
            print("直接按 Enter 继续采集，输入 q 结束。")
            continue

        if auto_scroll:
            captured_in_batch = 0
            for _ in range(auto_scroll_config.batch_screens):
                if needs_scroll_before_capture:
                    print("正在慢速滚动并等待页面稳定...")
                    perform_auto_scroll(adb_config=adb_config, config=auto_scroll_config)

                current_index = screen_index
                count = capture_one_screen(
                    session=session,
                    adb_config=adb_config,
                    screen_index=current_index,
                )
                _print_capture_result(current_index, count)
                screen_index += 1
                captured_in_batch += 1
                needs_scroll_before_capture = True

            print(f"已采集 {captured_in_batch} 屏；按 Enter 继续下一批，输入 q 结束。")
            continue

        count = capture_one_screen(session=session, adb_config=adb_config, screen_index=screen_index)
        _print_capture_result(screen_index, count)
        print("请手动滚动到下一屏；按 Enter 继续采集，输入 q 结束。")
        screen_index += 1


def main() -> None:
    args = parse_args()
    run_interactive(args)


if __name__ == "__main__":
    main()
