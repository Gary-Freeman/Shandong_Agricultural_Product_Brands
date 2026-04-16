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
    run_adb(config, ["shell", "uiautomator", "dump", remote_path])
    run_adb(config, ["pull", remote_path, str(output_path)])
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
