from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess
from typing import Sequence


DEFAULT_MUMU_ADB_PATH = Path(r"C:\Program Files\Netease\MuMu\nx_device\12.0\shell\adb.exe")
DEFAULT_REMOTE_XML = "/sdcard/pdd_window_dump.xml"
DEFAULT_REMOTE_SCREEN = "/sdcard/pdd_screen.png"


class AdbError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class AdbConfig:
    adb_path: Path
    device: str


def resolve_adb_path(explicit_path: str | Path | None = None) -> Path:
    if explicit_path is not None:
        path = Path(explicit_path)
        if path.exists():
            return path
        raise AdbError(f"ADB path does not exist: {path}. Please pass --adb-path to point at a valid adb executable.")

    if DEFAULT_MUMU_ADB_PATH.exists():
        return DEFAULT_MUMU_ADB_PATH

    fallback = shutil.which("adb")
    if fallback:
        return Path(fallback)

    raise AdbError(
        "Unable to find adb. Install MuMu or make adb available on PATH, or pass --adb-path to point at a valid adb executable."
    )


def _command_text(command: Sequence[str]) -> str:
    return " ".join(command)


def _adb_error_message(command: Sequence[str], exc: subprocess.CalledProcessError) -> str:
    detail = exc.stderr or exc.stdout or exc.output or ""
    detail_text = str(detail).strip()
    if detail_text:
        return f"ADB command failed: {_command_text(command)}: {detail_text}"
    return f"ADB command failed: {_command_text(command)}"


def _run_command(command: Sequence[str]) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            list(command),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        raise AdbError(_adb_error_message(command, exc)) from exc
    except OSError as exc:
        raise AdbError(f"ADB command failed to start: {_command_text(command)}: {exc}") from exc


def run_adb(config: AdbConfig, args: Sequence[str]) -> str:
    command = [str(config.adb_path), "-s", config.device, *list(args)]
    result = _run_command(command)
    return result.stdout


def connect_device(config: AdbConfig) -> str:
    command = [str(config.adb_path), "connect", config.device]
    result = _run_command(command)
    return result.stdout


def check_device_online(config: AdbConfig) -> bool:
    command = [str(config.adb_path), "devices", "-l"]
    result = _run_command(command)

    for line in result.stdout.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("List of devices attached"):
            continue
        parts = stripped.split()
        if not parts:
            continue
        if parts[0] != config.device:
            continue
        state = parts[1] if len(parts) > 1 else ""
        return state == "device"
    return False


def dump_window_xml(
    config: AdbConfig,
    output_path: Path,
    remote_path: str = DEFAULT_REMOTE_XML,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = output_path.with_suffix(f"{output_path.suffix}.tmp")

    output_path.unlink(missing_ok=True)
    temp_path.unlink(missing_ok=True)

    run_adb(config, ["shell", "rm", "-f", remote_path])
    run_adb(config, ["shell", "uiautomator", "dump", remote_path])
    try:
        run_adb(config, ["shell", "ls", "-l", remote_path])
    except AdbError as exc:
        raise AdbError(
            f"uiautomator dump did not create {remote_path}; refusing to reuse a stale XML dump."
        ) from exc

    run_adb(config, ["pull", remote_path, str(temp_path)])
    xml_text = temp_path.read_text(encoding="utf-8", errors="replace")
    if "<hierarchy" not in xml_text:
        temp_path.unlink(missing_ok=True)
        raise AdbError(f"Pulled XML dump from {remote_path} does not contain a hierarchy root.")

    temp_path.replace(output_path)
    return output_path


def capture_screenshot(
    config: AdbConfig,
    output_path: Path,
    remote_path: str = DEFAULT_REMOTE_SCREEN,
) -> Path:
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    run_adb(config, ["shell", "screencap", "-p", remote_path])
    run_adb(config, ["pull", remote_path, str(output_path)])
    return output_path


def swipe_up(
    config: AdbConfig,
    *,
    distance_px: int,
    duration_ms: int,
    start_x: int = 540,
    start_y: int = 1450,
) -> str:
    end_y = max(0, start_y - int(distance_px))
    return run_adb(
        config,
        [
            "shell",
            "input",
            "swipe",
            str(int(start_x)),
            str(int(start_y)),
            str(int(start_x)),
            str(end_y),
            str(int(duration_ms)),
        ],
    )
