from __future__ import annotations

import csv
import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/pinduoduo/03_recover_listings_from_screens_ocr.py"


def load_cli_module():
    spec = importlib.util.spec_from_file_location("tests.pinduoduo.test_ocr_recovery_cli__module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_default_output_dir_sits_next_to_sessions(tmp_path):
    module = load_cli_module()
    session_root = (
        tmp_path
        / "data/brands/boshan_mihoutao/pipelines/pinduoduo/listings/01_raw/sessions"
        / "20260417_193419_boshan_mihoutao"
    )

    assert module.default_output_dir(session_root) == (
        tmp_path
        / "data/brands/boshan_mihoutao/pipelines/pinduoduo/listings/01_raw/ocr_recovered"
        / "20260417_193419_boshan_mihoutao"
    )


def test_run_recovery_writes_ocr_outputs_from_session_screens(tmp_path, monkeypatch):
    module = load_cli_module()
    session_id = "20260417_193419_boshan_mihoutao"
    session_root = (
        tmp_path
        / "data/brands/boshan_mihoutao/pipelines/pinduoduo/listings/01_raw/sessions"
        / session_id
    )
    screen_dir = session_root / "screens" / "0001"
    screen_dir.mkdir(parents=True)
    (screen_dir / "screen.png").write_bytes(b"fake-png")
    (session_root / "metadata.json").write_text(
        json.dumps(
            {
                "brand_slug": "boshan_mihoutao",
                "search_keyword": "山东 淄博 博山 猕猴桃",
                "session_id": session_id,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    monkeypatch.setattr(module, "create_ocr_engine", lambda: object())
    monkeypatch.setattr(
        module,
        "run_ocr_image",
        lambda engine, image_path: [
            [[[30, 902], [482, 902], [482, 941], [30, 941]], "博山碧玉绿心猕猴桃当季", 0.98],
            [[[20, 1033], [345, 1033], [345, 1079], [20, 1079]], "￥199已抢119斤", 0.96],
        ],
    )

    written = module.run_recovery(
        SimpleNamespace(
            session_root=session_root,
            output_dir=None,
            min_confidence=0.5,
            max_screens=None,
        )
    )

    raw_rows = list(csv.DictReader(written.raw_csv.open(encoding="utf-8-sig")))
    block_rows = list(csv.DictReader(written.blocks_csv.open(encoding="utf-8-sig")))
    assert raw_rows[0]["raw_title"] == "博山碧玉绿心猕猴桃当季"
    assert raw_rows[0]["raw_price_text"] == "￥ 199"
    assert raw_rows[0]["ocr_path"] == "screens/0001/ocr.txt"
    assert block_rows[0]["screenshot_path"] == str(screen_dir / "screen.png")
    assert (written.raw_csv.parent / "screens" / "0001" / "ocr.txt").exists()
    assert json.loads(written.metadata_json.read_text(encoding="utf-8"))["source_session_id"] == session_id
