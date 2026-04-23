from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/pinduoduo/05_capture_detail_manual.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.pinduoduo.test_capture_detail_manual_cli__module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_run_interactive_captures_multiple_detail_screens_in_one_session(monkeypatch, tmp_path, capsys):
    module = load_cli_module()
    session = SimpleNamespace(root=tmp_path / "session", session_id="detail-session-1")
    session.root.mkdir(parents=True, exist_ok=True)
    args = SimpleNamespace(
        repo_root=tmp_path,
        brand_slug="tengzhou_malingshu",
        target_id="tengzhou_malingshu_pdd_analysis_000011",
        device="127.0.0.1:16416",
        adb_path=None,
        notes="manual detail test",
    )
    calls: list[dict[str, object]] = []

    monkeypatch.setattr(module, "resolve_adb_path", lambda adb_path=None: Path("C:/adb.exe"))
    monkeypatch.setattr(module, "check_device_online", lambda config: True)
    monkeypatch.setattr(module, "create_page_capture_session", lambda **kwargs: session)
    monkeypatch.setattr(
        module,
        "capture_one_detail_screen",
        lambda **kwargs: calls.append(kwargs) or (tmp_path / "session.csv", tmp_path / "brand.csv"),
    )
    monkeypatch.setattr("builtins.input", lambda prompt="": next(inputs))

    inputs = iter(["", "", "q"])
    result = module.run_interactive(args)

    out = capsys.readouterr().out
    assert result == (tmp_path / "session.csv", tmp_path / "brand.csv")
    assert "detail-session-1" in out
    assert [call["capture_index"] for call in calls] == [1, 2]
    assert all(call["session"] is session for call in calls)
    assert all(call["target_id"] == "tengzhou_malingshu_pdd_analysis_000011" for call in calls)
