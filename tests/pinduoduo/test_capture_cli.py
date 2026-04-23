from __future__ import annotations

import csv
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/pinduoduo/01_capture_listings_manual.py"
REPO_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="\u6d4b\u8bd5\u5546\u54c1" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,820][523,849]" />
  <node index="2" text="\u00a5" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,904][29,928]" />
  <node index="3" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,894][48,931]" />
  <node index="4" text="\u5168\u5e97\u603b\u552e394\u4e07+\u4ef6" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[82,898][280,927]" />
</node></hierarchy>
"""


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.pinduoduo.test_capture_cli__module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_parse_args_uses_default_device_and_repo_root():
    module = load_cli_module()

    args = module.parse_args(["--brand-slug", "zhangqiu_dacong", "--search-keyword", "\u7ae0\u4e18\u5927\u8471"])

    assert args.brand_slug == "zhangqiu_dacong"
    assert args.search_keyword == "\u7ae0\u4e18\u5927\u8471"
    assert args.repo_root == Path(".")
    assert args.device == module.DEFAULT_DEVICE
    assert args.adb_path is None


def test_parse_args_reads_all_explicit_options(tmp_path):
    module = load_cli_module()
    adb_path = tmp_path / "adb.exe"

    args = module.parse_args(
        [
            "--brand-slug",
            "zhangqiu_dacong",
            "--search-keyword",
            "\u7ae0\u4e18\u5927\u8471",
            "--repo-root",
            str(tmp_path),
            "--device",
            "127.0.0.1:5555",
            "--adb-path",
            str(adb_path),
        ]
    )

    assert args.brand_slug == "zhangqiu_dacong"
    assert args.search_keyword == "\u7ae0\u4e18\u5927\u8471"
    assert args.repo_root == tmp_path
    assert args.device == "127.0.0.1:5555"
    assert args.adb_path == adb_path


def test_parse_args_reads_auto_scroll_options():
    module = load_cli_module()

    args = module.parse_args(
        [
            "--brand-slug",
            "huangdao_lanmei",
            "--search-keyword",
            "\u5c71\u4e1c \u9752\u5c9b \u9ec4\u5c9b \u84dd\u8393",
            "--auto-scroll",
            "--batch-screens",
            "4",
            "--scroll-distance",
            "480",
            "--scroll-jitter",
            "30",
            "--scroll-duration-ms",
            "700",
            "--settle-seconds",
            "6",
            "--settle-jitter-seconds",
            "1.5",
            "--micro-scroll-distance",
            "80",
            "--micro-scroll-jitter",
            "20",
            "--micro-scroll-probability",
            "0.25",
            "--micro-scroll-duration-ms",
            "450",
            "--micro-scroll-delay-seconds",
            "1.2",
        ]
    )

    assert args.auto_scroll is True
    assert args.batch_screens == 4
    assert args.scroll_distance == 480
    assert args.scroll_jitter == 30
    assert args.scroll_duration_ms == 700
    assert args.settle_seconds == 6
    assert args.settle_jitter_seconds == 1.5
    assert args.micro_scroll_distance == 80
    assert args.micro_scroll_jitter == 20
    assert args.micro_scroll_probability == 0.25
    assert args.micro_scroll_duration_ms == 450
    assert args.micro_scroll_delay_seconds == 1.2


def test_script_help_runs_from_repo_root():
    result = subprocess.run(
        [sys.executable, str(MODULE_PATH), "--help"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0
    assert "--brand-slug" in result.stdout
    assert "--search-keyword" in result.stdout


def test_capture_one_screen_writes_expected_files(tmp_path, monkeypatch):
    module = load_cli_module()
    from scripts.pinduoduo._adb import AdbConfig
    from scripts.pinduoduo._listing_session import create_session

    session = create_session(
        repo_root=tmp_path,
        brand_slug="zhangqiu_dacong",
        search_keyword="\u7ae0\u4e18\u5927\u8471",
        device="127.0.0.1:16384",
        adb_path="C:/adb.exe",
        now_text="20260416_142000",
    )
    adb_config = AdbConfig(adb_path=Path("C:/adb.exe"), device="127.0.0.1:16384")
    screen_dir = session.screens_root / "0001"
    xml_path = screen_dir / "window.xml"
    screenshot_path = screen_dir / "screen.png"

    calls: list[tuple[str, Path]] = []

    def fake_capture_screenshot(config, output_path):
        calls.append(("screen", Path(output_path)))
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"png-bytes")
        return output_path

    def fake_dump_window_xml(config, output_path):
        calls.append(("xml", Path(output_path)))
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(SAMPLE_XML, encoding="utf-8")
        return output_path

    monkeypatch.setattr(module, "capture_screenshot", fake_capture_screenshot)
    monkeypatch.setattr(module, "dump_window_xml", fake_dump_window_xml)

    count = module.capture_one_screen(session=session, adb_config=adb_config, screen_index=1)

    assert count == 1
    assert calls == [("screen", screenshot_path), ("xml", xml_path)]
    assert screenshot_path.exists()
    assert xml_path.exists()
    assert (screen_dir / "ui_text_nodes.csv").exists()
    assert session.session_csv_path.exists()
    assert session.brand_raw_csv_path.exists()

    session_rows = list(csv.DictReader(session.session_csv_path.open(encoding="utf-8-sig")))
    brand_rows = list(csv.DictReader(session.brand_raw_csv_path.open(encoding="utf-8-sig")))
    assert len(session_rows) == 1
    assert len(brand_rows) == 1
    assert session_rows[0]["raw_title"] == "\u6d4b\u8bd5\u5546\u54c1"
    assert session_rows[0]["raw_price_text"] == "\u00a5 7"
    assert brand_rows[0]["session_id"] == session.session_id


def test_capture_one_screen_records_dump_error_without_writing_raw(tmp_path, monkeypatch):
    module = load_cli_module()
    from scripts.pinduoduo._adb import AdbConfig, AdbError
    from scripts.pinduoduo._listing_session import create_session

    session = create_session(
        repo_root=tmp_path,
        brand_slug="boshan_mihoutao",
        search_keyword="\u5c71\u4e1c \u6dc4\u535a \u535a\u5c71 \u7315\u7334\u6843",
        device="127.0.0.1:16384",
        adb_path="C:/adb.exe",
        now_text="20260417_200000",
    )
    adb_config = AdbConfig(adb_path=Path("C:/adb.exe"), device="127.0.0.1:16384")
    screen_dir = session.screens_root / "0001"
    screenshot_path = screen_dir / "screen.png"

    def fake_capture_screenshot(config, output_path):
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(b"png-bytes")
        return output_path

    def fake_dump_window_xml(config, output_path):
        raise AdbError("uiautomator dump did not create /sdcard/pdd_window_dump.xml")

    monkeypatch.setattr(module, "capture_screenshot", fake_capture_screenshot)
    monkeypatch.setattr(module, "dump_window_xml", fake_dump_window_xml)

    with pytest.raises(AdbError, match="did not create"):
        module.capture_one_screen(session=session, adb_config=adb_config, screen_index=1)

    error_path = screen_dir / "dump_error.txt"
    assert screenshot_path.exists()
    assert error_path.exists()
    assert "did not create" in error_path.read_text(encoding="utf-8")
    assert not (screen_dir / "window.xml").exists()
    assert not (screen_dir / "ui_text_nodes.csv").exists()
    assert not session.session_csv_path.exists()
    assert not session.brand_raw_csv_path.exists()


def test_run_interactive_raises_when_device_is_offline(monkeypatch):
    module = load_cli_module()
    args = SimpleNamespace(
        repo_root=Path("."),
        brand_slug="zhangqiu_dacong",
        search_keyword="\u7ae0\u4e18\u5927\u8471",
        device="127.0.0.1:16384",
        adb_path=None,
    )

    monkeypatch.setattr(module, "resolve_adb_path", lambda adb_path=None: Path("C:/adb.exe"))
    monkeypatch.setattr(module, "check_device_online", lambda config: False)
    monkeypatch.setattr(module, "connect_device", lambda config: "unable to connect")

    with pytest.raises(SystemExit, match="\u8bbe\u5907\u4e0d\u5728\u7ebf"):
        module.run_interactive(args)


def test_run_interactive_connects_then_continues_when_initially_offline(monkeypatch, tmp_path):
    module = load_cli_module()
    session = SimpleNamespace(root=tmp_path / "session", session_id="session-1")
    session.root.mkdir(parents=True, exist_ok=True)

    args = SimpleNamespace(
        repo_root=tmp_path,
        brand_slug="zhangqiu_dacong",
        search_keyword="\u7ae0\u4e18\u5927\u8471",
        device="127.0.0.1:16384",
        adb_path=None,
    )

    online_checks = iter([False, True])
    calls = {"connect": 0, "captures": []}

    monkeypatch.setattr(module, "resolve_adb_path", lambda adb_path=None: Path("C:/adb.exe"))
    monkeypatch.setattr(module, "check_device_online", lambda config: next(online_checks))
    monkeypatch.setattr(module, "connect_device", lambda config: calls.__setitem__("connect", calls["connect"] + 1))
    monkeypatch.setattr(module, "create_session", lambda **kwargs: session)
    monkeypatch.setattr(module, "capture_one_screen", lambda **kwargs: calls["captures"].append(kwargs) or 2)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    inputs = iter(["", "q"])
    module.run_interactive(args)

    assert calls["connect"] == 1
    assert len(calls["captures"]) == 1


def test_run_interactive_captures_one_screen_then_exits(monkeypatch, tmp_path, capsys):
    module = load_cli_module()
    session = SimpleNamespace(root=tmp_path / "session", session_id="session-1")
    session.root.mkdir(parents=True, exist_ok=True)

    args = SimpleNamespace(
        repo_root=tmp_path,
        brand_slug="zhangqiu_dacong",
        search_keyword="\u7ae0\u4e18\u5927\u8471",
        device="127.0.0.1:16384",
        adb_path=None,
    )

    captured = {"calls": []}

    monkeypatch.setattr(module, "resolve_adb_path", lambda adb_path=None: Path("C:/adb.exe"))
    monkeypatch.setattr(module, "check_device_online", lambda config: True)
    monkeypatch.setattr(module, "create_session", lambda **kwargs: session)
    monkeypatch.setattr(module, "capture_one_screen", lambda **kwargs: captured["calls"].append(kwargs) or 3)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    inputs = iter(["", "q"])
    module.run_interactive(args)

    out = capsys.readouterr().out
    assert "\u786e\u8ba4\u6a21\u62df\u5668\u5df2\u505c\u7559\u5728\u62fc\u591a\u591a\u5546\u54c1\u5217\u8868\u9875" in out
    assert "\u672c\u5c4f\u89e3\u6790\u51fa 3 \u6761\u5546\u54c1\u5019\u9009" in out
    assert "session-1" in out or str(session.root) in out
    assert len(captured["calls"]) == 1
    assert captured["calls"][0]["screen_index"] == 1


def test_run_interactive_auto_scroll_captures_one_batch_then_exits(monkeypatch, tmp_path, capsys):
    module = load_cli_module()
    session = SimpleNamespace(root=tmp_path / "session", session_id="session-1")
    session.root.mkdir(parents=True, exist_ok=True)

    args = SimpleNamespace(
        repo_root=tmp_path,
        brand_slug="huangdao_lanmei",
        search_keyword="\u5c71\u4e1c \u9752\u5c9b \u9ec4\u5c9b \u84dd\u8393",
        device="127.0.0.1:16384",
        adb_path=None,
        auto_scroll=True,
        batch_screens=3,
        scroll_distance=500,
        scroll_jitter=0,
        scroll_duration_ms=850,
        settle_seconds=0,
        settle_jitter_seconds=0,
        micro_scroll_distance=100,
        micro_scroll_jitter=0,
        micro_scroll_probability=0,
        micro_scroll_duration_ms=500,
        micro_scroll_delay_seconds=0,
    )

    captured = {"calls": []}
    scrolls = []

    monkeypatch.setattr(module, "resolve_adb_path", lambda adb_path=None: Path("C:/adb.exe"))
    monkeypatch.setattr(module, "check_device_online", lambda config: True)
    monkeypatch.setattr(module, "create_session", lambda **kwargs: session)
    monkeypatch.setattr(module, "capture_one_screen", lambda **kwargs: captured["calls"].append(kwargs) or 2)
    monkeypatch.setattr(module, "perform_auto_scroll", lambda **kwargs: scrolls.append(kwargs))
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    inputs = iter(["", "q"])
    module.run_interactive(args)

    out = capsys.readouterr().out
    assert "\u5df2\u91c7\u96c6 3 \u5c4f" in out
    assert [call["screen_index"] for call in captured["calls"]] == [1, 2, 3]
    assert len(scrolls) == 2
