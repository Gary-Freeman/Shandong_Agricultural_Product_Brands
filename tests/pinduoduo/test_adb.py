from __future__ import annotations

import subprocess
from types import SimpleNamespace
from pathlib import Path

import pytest


def test_resolve_adb_path_prefers_explicit_existing_path(tmp_path, monkeypatch):
    from scripts.pinduoduo._adb import resolve_adb_path

    adb_path = tmp_path / "adb.exe"
    adb_path.write_text("stub", encoding="utf-8")

    monkeypatch.setattr(Path, "exists", lambda self: self == adb_path)
    assert resolve_adb_path(adb_path) == adb_path


def test_resolve_adb_path_rejects_missing_explicit_path(tmp_path):
    from scripts.pinduoduo._adb import AdbError, resolve_adb_path

    missing_path = tmp_path / "missing-adb.exe"

    with pytest.raises(AdbError, match="--adb-path"):
        resolve_adb_path(missing_path)


def test_resolve_adb_path_uses_default_mumu_path_when_present(monkeypatch):
    from scripts.pinduoduo import _adb

    monkeypatch.setattr(Path, "exists", lambda self: self == _adb.DEFAULT_MUMU_ADB_PATH)
    monkeypatch.setattr(_adb.shutil, "which", lambda name: None)

    assert _adb.resolve_adb_path() == _adb.DEFAULT_MUMU_ADB_PATH


def test_resolve_adb_path_falls_back_to_path_lookup(monkeypatch):
    from scripts.pinduoduo import _adb

    found_path = Path(r"C:\tools\adb.exe")
    monkeypatch.setattr(Path, "exists", lambda self: False)
    monkeypatch.setattr(_adb.shutil, "which", lambda name: str(found_path) if name == "adb" else None)

    assert _adb.resolve_adb_path() == found_path


def test_run_adb_builds_command_and_returns_stdout(monkeypatch):
    from scripts.pinduoduo._adb import AdbConfig, run_adb

    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["kwargs"] = kwargs

        class Result:
            stdout = "hello"

        return Result()

    monkeypatch.setattr(subprocess, "run", fake_run)

    output = run_adb(AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"), ["shell", "getprop"])

    assert output == "hello"
    assert captured["command"] == [r"C:\adb.exe", "-s", "127.0.0.1:16384", "shell", "getprop"]
    assert captured["kwargs"]["capture_output"] is True
    assert captured["kwargs"]["text"] is True
    assert captured["kwargs"]["encoding"] == "utf-8"
    assert captured["kwargs"]["errors"] == "replace"
    assert captured["kwargs"]["check"] is True


def test_run_adb_wraps_process_errors(monkeypatch):
    from scripts.pinduoduo._adb import AdbConfig, AdbError, run_adb

    def fake_run(*args, **kwargs):
        raise subprocess.CalledProcessError(1, args[0], output="stdout bits", stderr="stderr bits")

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(AdbError, match="stderr bits"):
        run_adb(AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"), ["shell", "getprop"])


@pytest.mark.parametrize(
    "exc",
    [
        FileNotFoundError(2, "The system cannot find the file specified", r"C:\adb.exe"),
        PermissionError(13, "Permission denied", r"C:\adb.exe"),
        OSError(193, "%1 is not a valid Win32 application", r"C:\adb.exe"),
    ],
)
def test_run_adb_wraps_os_errors(monkeypatch, exc):
    from scripts.pinduoduo._adb import AdbConfig, AdbError, run_adb

    def fake_run(*args, **kwargs):
        raise exc

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(AdbError, match=r"adb\.exe|Permission denied|Win32 application"):
        run_adb(AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"), ["shell", "getprop"])


@pytest.mark.parametrize(
    "stdout, expected",
    [
        ("List of devices attached\n127.0.0.1:16384\tdevice product:mumu model:MuMu device:emu\n", True),
        ("List of devices attached\n127.0.0.1:16384\toffline\n", False),
        ("List of devices attached\n127.0.0.1:16384\tunauthorized\n", False),
        ("List of devices attached\n127.0.0.1:5555\tdevice\n", False),
        ("List of devices attached\n", False),
    ],
)
def test_check_device_online_parses_device_state(monkeypatch, stdout, expected):
    from scripts.pinduoduo._adb import AdbConfig, check_device_online

    def fake_run(command, **kwargs):
        assert command == [r"C:\adb.exe", "devices", "-l"]
        return SimpleNamespace(stdout=stdout)

    monkeypatch.setattr(subprocess, "run", fake_run)

    assert check_device_online(AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384")) is expected


def test_check_device_online_wraps_command_failure(monkeypatch):
    from scripts.pinduoduo._adb import AdbConfig, AdbError, check_device_online

    def fake_run(*args, **kwargs):
        raise subprocess.CalledProcessError(1, args[0], output="list stdout", stderr="device offline? no, adb failed")

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(AdbError, match=r"adb\.exe devices -l: device offline\? no, adb failed"):
        check_device_online(AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"))


def test_connect_device_runs_adb_connect_without_device_selector(monkeypatch):
    from scripts.pinduoduo._adb import AdbConfig, connect_device

    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        return SimpleNamespace(stdout="connected to 127.0.0.1:16384\n")

    monkeypatch.setattr(subprocess, "run", fake_run)

    output = connect_device(AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"))

    assert output == "connected to 127.0.0.1:16384\n"
    assert captured["command"] == [r"C:\adb.exe", "connect", "127.0.0.1:16384"]


def test_dump_window_xml_runs_dump_then_pull(monkeypatch, tmp_path):
    from scripts.pinduoduo._adb import AdbConfig, dump_window_xml

    calls = []

    def fake_run_adb(config, args):
        calls.append(list(args))
        if args[0] == "pull":
            Path(args[2]).write_text("<hierarchy></hierarchy>", encoding="utf-8")
        return "ok"

    monkeypatch.setattr("scripts.pinduoduo._adb.run_adb", fake_run_adb)

    output_path = tmp_path / "nested" / "window.xml"
    result = dump_window_xml(
        AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"),
        output_path,
        remote_path="/sdcard/test_dump.xml",
    )

    assert result == output_path
    assert output_path.parent.exists()
    assert output_path.read_text(encoding="utf-8") == "<hierarchy></hierarchy>"
    assert calls == [
        ["shell", "rm", "-f", "/sdcard/test_dump.xml"],
        ["shell", "uiautomator", "dump", "/sdcard/test_dump.xml"],
        ["shell", "ls", "-l", "/sdcard/test_dump.xml"],
        ["pull", "/sdcard/test_dump.xml", str(output_path.with_suffix(".xml.tmp"))],
    ]


def test_dump_window_xml_rejects_missing_remote_dump_without_using_stale_local(monkeypatch, tmp_path):
    from scripts.pinduoduo._adb import AdbConfig, AdbError, dump_window_xml

    calls = []

    def fake_run_adb(config, args):
        calls.append(list(args))
        if args[:3] == ["shell", "ls", "-l"]:
            raise AdbError("No such file or directory")
        return "ERROR: null root node returned by UiTestAutomationBridge."

    monkeypatch.setattr("scripts.pinduoduo._adb.run_adb", fake_run_adb)

    output_path = tmp_path / "window.xml"
    output_path.write_text("<hierarchy>old stale local</hierarchy>", encoding="utf-8")

    with pytest.raises(AdbError, match="did not create"):
        dump_window_xml(
            AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"),
            output_path,
            remote_path="/sdcard/test_dump.xml",
        )

    assert not output_path.exists()
    assert ["pull", "/sdcard/test_dump.xml", str(output_path.with_suffix(".xml.tmp"))] not in calls


def test_capture_screenshot_runs_screencap_then_pull(monkeypatch, tmp_path):
    from scripts.pinduoduo._adb import AdbConfig, capture_screenshot

    calls = []

    def fake_run_adb(config, args):
        calls.append(list(args))
        return "ok"

    monkeypatch.setattr("scripts.pinduoduo._adb.run_adb", fake_run_adb)

    output_path = tmp_path / "nested" / "screen.png"
    result = capture_screenshot(
        AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"),
        output_path,
        remote_path="/sdcard/test_screen.png",
    )

    assert result == output_path
    assert output_path.parent.exists()
    assert calls == [
        ["shell", "screencap", "-p", "/sdcard/test_screen.png"],
        ["pull", "/sdcard/test_screen.png", str(output_path)],
    ]


def test_swipe_up_runs_input_swipe_with_distance(monkeypatch):
    from scripts.pinduoduo._adb import AdbConfig, swipe_up

    calls = []

    def fake_run_adb(config, args):
        calls.append(list(args))
        return "ok"

    monkeypatch.setattr("scripts.pinduoduo._adb.run_adb", fake_run_adb)

    swipe_up(
        AdbConfig(adb_path=Path(r"C:\adb.exe"), device="127.0.0.1:16384"),
        distance_px=520,
        duration_ms=800,
        start_x=540,
        start_y=1450,
    )

    assert calls == [["shell", "input", "swipe", "540", "1450", "540", "930", "800"]]
