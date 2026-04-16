# Pinduoduo Listing Manual Capture Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a semi-automated Pinduoduo listing-page capture tool that saves ADB screenshots, UI XML evidence, parsed listing candidates, and brand-level raw CSV files.

**Architecture:** Keep ADB interaction, XML parsing, session persistence, and CLI orchestration in separate focused modules under `scripts/pinduoduo/`. Unit-test pure parsing and persistence with fixture XML and temporary directories; verify real ADB capture manually against the MuMu emulator.

**Tech Stack:** Python 3, standard library `subprocess`/`argparse`/`xml.etree.ElementTree`, pandas, pytest, MuMu ADB, Android `uiautomator`.

---

## Scope Check

The approved spec covers one subsystem: a listing-page-only, human-paced Pinduoduo capture MVP. It excludes detail pages, comment pages, forced OCR dependency, Charles-based interface parsing, login automation, and automatic high-frequency scrolling. This plan only produces the listing raw-capture layer under `listings/01_raw`.

## File Structure

- Create `scripts/pinduoduo/__init__.py`: package marker.
- Create `scripts/pinduoduo/_xml_parser.py`: pure XML parsing and listing-card extraction.
- Create `scripts/pinduoduo/_listing_session.py`: session directory, metadata, CSV persistence, and brand-level append/deduplication.
- Create `scripts/pinduoduo/_adb.py`: MuMu/System ADB wrapper.
- Create `scripts/pinduoduo/01_capture_listings_manual.py`: interactive manual capture CLI.
- Create `tests/pinduoduo/__init__.py`: test package marker.
- Create `tests/pinduoduo/test_xml_parser.py`: XML parser tests.
- Create `tests/pinduoduo/test_listing_session.py`: session persistence tests.
- Create `tests/pinduoduo/test_adb.py`: ADB wrapper tests using monkeypatch.
- Create `tests/pinduoduo/test_capture_cli.py`: CLI orchestration tests using monkeypatch.
- Create `docs/pipeline_flow/pinduoduo_pipeline.md`: first-version Pinduoduo pipeline doc.
- Modify `README.md`: add Pinduoduo manual-capture run command.

## Task 1: Add XML Parser Core

**Files:**
- Create: `scripts/pinduoduo/__init__.py`
- Create: `scripts/pinduoduo/_xml_parser.py`
- Create: `tests/pinduoduo/__init__.py`
- Create: `tests/pinduoduo/test_xml_parser.py`

- [ ] **Step 1: Write the failing XML parser tests**

Create `tests/pinduoduo/__init__.py`:

```python
"""Pytest package for Pinduoduo capture tests."""
```

Create `tests/pinduoduo/test_xml_parser.py`:

```python
from scripts.pinduoduo._xml_parser import (
    PARSER_VERSION,
    extract_listing_cards,
    extract_text_nodes,
    parse_bounds,
)

SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="综合" resource-id="com.xunmeng.pinduoduo:id/title" class="android.widget.TextView" bounds="[28,130][76,200]" />
  <node index="2" text="五星好店" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[30,211][118,260]" />
  <node index="3" text="【新鲜山东净大葱】山东新鲜大葱" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,820][523,849]" />
  <node index="4" text="10万+人下单后3天内收到货" resource-id="" class="android.widget.TextView" bounds="[14,859][276,884]" />
  <node index="5" text="先用后付" resource-id="" class="android.widget.TextView" bounds="[283,859][394,884]" />
  <node index="6" text="限购1件" resource-id="" class="android.widget.TextView" bounds="[401,859][490,884]" />
  <node index="7" text="¥" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,904][29,928]" />
  <node index="8" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,894][48,931]" />
  <node index="9" text="全店总售394万+件" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[82,898][280,927]" />
  <node index="10" text="【叶葱】山东铁杆精品大葱章丘新鲜蔬菜" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,820][1066,849]" />
  <node index="11" text="1.5万人下单后2天内收到货" resource-id="" class="android.widget.TextView" bounds="[557,859][813,884]" />
  <node index="12" text="坏了包赔" resource-id="" class="android.widget.TextView" bounds="[938,859][1022,884]" />
  <node index="13" text="券后" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[557,902][599,926]" />
  <node index="14" text="¥" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[603,904][616,928]" />
  <node index="15" text="5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[618,894][656,931]" />
  <node index="16" text="全店总售128万+件" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[661,898][858,927]" />
</node></hierarchy>
"""

def test_parse_bounds_returns_integer_tuple():
    assert parse_bounds("[14,820][523,849]") == (14, 820, 523, 849)

def test_extract_text_nodes_keeps_text_and_geometry():
    nodes = extract_text_nodes(SAMPLE_XML)
    assert len(nodes) == 16
    title = next(node for node in nodes if node.text.startswith("【新鲜"))
    assert title.resource_id == "com.xunmeng.pinduoduo:id/tv_title"
    assert (title.left, title.top, title.right, title.bottom) == (14, 820, 523, 849)

def test_extract_listing_cards_groups_two_visible_cards():
    cards = extract_listing_cards(
        extract_text_nodes(SAMPLE_XML),
        brand_slug="zhangqiu_dacong",
        search_keyword="章丘大葱",
        session_id="20260416_142000_zhangqiu_dacong",
        screen_index=1,
        screenshot_path="screens/0001/screen.png",
        xml_path="screens/0001/window.xml",
        capture_time="2026-04-16T14:20:00+08:00",
    )

    assert len(cards) == 2
    assert cards[0]["platform"] == "pinduoduo"
    assert cards[0]["parser_version"] == PARSER_VERSION
    assert cards[0]["raw_title"] == "【新鲜山东净大葱】山东新鲜大葱"
    assert cards[0]["raw_price_text"] == "¥ 7"
    assert cards[0]["raw_heat_text"] == "10万+人下单后3天内收到货 | 全店总售394万+件"
    assert cards[0]["raw_service_text"] == "先用后付 | 限购1件"
    assert cards[0]["title_bounds"] == "[14,820][523,849]"
    assert "综合" not in cards[0]["source_text"]
    assert cards[1]["raw_title"] == "【叶葱】山东铁杆精品大葱章丘新鲜蔬菜"
    assert cards[1]["raw_price_text"] == "券后 ¥ 5.9"
    assert cards[1]["raw_heat_text"] == "1.5万人下单后2天内收到货 | 全店总售128万+件"
    assert cards[1]["raw_service_text"] == "坏了包赔"
```

- [ ] **Step 2: Run the XML parser tests to verify they fail**

Run:

```powershell
pytest tests/pinduoduo/test_xml_parser.py -v
```

Expected: FAIL with `ModuleNotFoundError` or missing symbols.

- [ ] **Step 3: Implement the XML parser module**

Create `scripts/pinduoduo/__init__.py`:

```python
"""Pinduoduo listing capture helpers and CLI entry points."""
```

Create `scripts/pinduoduo/_xml_parser.py`:

```python
from __future__ import annotations

from dataclasses import asdict, dataclass
import re
import xml.etree.ElementTree as ET

PARSER_VERSION = "pdd_listing_xml_v1"
TITLE_RESOURCE_ID = "com.xunmeng.pinduoduo:id/tv_title"
HEADER_MAX_BOTTOM = 300
CARD_LOOKAHEAD_PX = 140
PRICE_PREFIXES = {"券后", "限1件", "券后价"}
HEAT_KEYWORDS = ("人下单", "已拼", "已抢", "全店总售")
SERVICE_KEYWORDS = ("先用后付", "坏了包赔", "限购", "限1件", "立减")

@dataclass(frozen=True)
class TextNode:
    text: str
    class_name: str
    resource_id: str
    bounds: str
    left: int
    top: int
    right: int
    bottom: int

    @property
    def center_x(self) -> float:
        return (self.left + self.right) / 2

def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "").replace("\u3000", " ").replace("\xa0", " ")).strip()

def parse_bounds(bounds: str) -> tuple[int, int, int, int]:
    match = re.fullmatch(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", clean_text(bounds))
    if not match:
        raise ValueError(f"Invalid Android bounds: {bounds}")
    return tuple(int(part) for part in match.groups())

def format_bounds(left: int, top: int, right: int, bottom: int) -> str:
    return f"[{left},{top}][{right},{bottom}]"

def extract_text_nodes(xml_text: str) -> list[TextNode]:
    root = ET.fromstring(xml_text)
    nodes: list[TextNode] = []
    for element in root.iter("node"):
        text = clean_text(element.attrib.get("text", ""))
        if not text:
            continue
        bounds = clean_text(element.attrib.get("bounds", ""))
        left, top, right, bottom = parse_bounds(bounds)
        nodes.append(TextNode(text, clean_text(element.attrib.get("class", "")), clean_text(element.attrib.get("resource-id", "")), bounds, left, top, right, bottom))
    return nodes

def text_nodes_to_records(nodes: list[TextNode]) -> list[dict[str, object]]:
    return [asdict(node) for node in nodes]

def _is_title_node(node: TextNode) -> bool:
    return node.resource_id == TITLE_RESOURCE_ID and node.bottom > HEADER_MAX_BOTTOM

def _same_listing_column(candidate: TextNode, title: TextNode) -> bool:
    return max(0, title.left - 30) <= candidate.center_x <= title.right + 30

def _near_title(candidate: TextNode, title: TextNode) -> bool:
    return candidate is title or (_same_listing_column(candidate, title) and title.top - 20 <= candidate.top <= title.top + CARD_LOOKAHEAD_PX)

def _card_bounds(nodes: list[TextNode]) -> str:
    return format_bounds(min(node.left for node in nodes), min(node.top for node in nodes), max(node.right for node in nodes), max(node.bottom for node in nodes))

def _join_texts(texts: list[str]) -> str:
    unique: list[str] = []
    for text in texts:
        if text and text not in unique:
            unique.append(text)
    return " | ".join(unique)

def _extract_price_text(nodes: list[TextNode]) -> str:
    ordered = sorted(nodes, key=lambda node: (node.top, node.left))
    for index, node in enumerate(ordered):
        if node.text == "¥":
            parts: list[str] = []
            if index >= 1 and ordered[index - 1].text in PRICE_PREFIXES:
                parts.append(ordered[index - 1].text)
            parts.append("¥")
            if index + 1 < len(ordered) and re.fullmatch(r"\d+(?:\.\d+)?", ordered[index + 1].text):
                parts.append(ordered[index + 1].text)
            return " ".join(parts)
    return ""

def _extract_keyword_text(nodes: list[TextNode], keywords: tuple[str, ...]) -> str:
    return _join_texts([node.text for node in sorted(nodes, key=lambda item: (item.top, item.left)) if any(keyword in node.text for keyword in keywords)])

def extract_listing_cards(nodes: list[TextNode], *, brand_slug: str, search_keyword: str, session_id: str, screen_index: int, screenshot_path: str, xml_path: str, capture_time: str, ocr_path: str = "") -> list[dict[str, object]]:
    title_nodes = sorted([node for node in nodes if _is_title_node(node)], key=lambda node: (node.top, node.left))
    cards: list[dict[str, object]] = []
    for card_index, title in enumerate(title_nodes, start=1):
        card_nodes = sorted([node for node in nodes if _near_title(node, title)], key=lambda node: (node.top, node.left))
        cards.append({
            "brand_slug": brand_slug,
            "platform": "pinduoduo",
            "search_keyword": search_keyword,
            "session_id": session_id,
            "screen_index": screen_index,
            "card_index": card_index,
            "raw_title": title.text,
            "raw_price_text": _extract_price_text(card_nodes),
            "raw_heat_text": _extract_keyword_text(card_nodes, HEAT_KEYWORDS),
            "raw_service_text": _extract_keyword_text(card_nodes, SERVICE_KEYWORDS),
            "source_text": " ".join(node.text for node in card_nodes),
            "title_bounds": title.bounds,
            "card_bounds": _card_bounds(card_nodes),
            "screenshot_path": screenshot_path,
            "xml_path": xml_path,
            "ocr_path": ocr_path,
            "capture_time": capture_time,
            "parser_version": PARSER_VERSION,
            "notes": "",
        })
    return cards
```

- [ ] **Step 4: Run the XML parser tests to verify they pass**

Run:

```powershell
pytest tests/pinduoduo/test_xml_parser.py -v
```

Expected: PASS with 3 passed tests.

- [ ] **Step 5: Commit the XML parser task**

Run:

```powershell
git add scripts/pinduoduo/__init__.py scripts/pinduoduo/_xml_parser.py tests/pinduoduo/__init__.py tests/pinduoduo/test_xml_parser.py
git commit -m "feat: add pinduoduo XML listing parser"
```

## Task 2: Add Listing Session Persistence

**Files:**
- Create: `scripts/pinduoduo/_listing_session.py`
- Create: `tests/pinduoduo/test_listing_session.py`

- [ ] **Step 1: Write the failing session persistence tests**

Create `tests/pinduoduo/test_listing_session.py`:

```python
from pathlib import Path

import pandas as pd

from scripts.pinduoduo._listing_session import OUTPUT_COLUMNS, create_session, write_brand_raw_csv, write_screen_text_nodes, write_session_rows
from scripts.pinduoduo._xml_parser import TextNode

def test_create_session_writes_metadata_and_directories(tmp_path: Path):
    session = create_session(repo_root=tmp_path, brand_slug="zhangqiu_dacong", search_keyword="章丘大葱", device="127.0.0.1:16384", adb_path="adb.exe", now_text="20260416_142000")
    assert session.session_id == "20260416_142000_zhangqiu_dacong"
    assert session.root.exists()
    assert session.screens_root.exists()
    metadata_text = (session.root / "metadata.json").read_text(encoding="utf-8")
    assert '"brand_slug": "zhangqiu_dacong"' in metadata_text
    assert '"search_keyword": "章丘大葱"' in metadata_text
    assert '"ocr_enabled": false' in metadata_text

def test_write_screen_text_nodes_creates_csv(tmp_path: Path):
    session = create_session(repo_root=tmp_path, brand_slug="zhangqiu_dacong", search_keyword="章丘大葱", device="127.0.0.1:16384", adb_path="adb.exe", now_text="20260416_142000")
    nodes = [TextNode("【新鲜山东净大葱】山东新鲜大葱", "android.widget.TextView", "com.xunmeng.pinduoduo:id/tv_title", "[14,820][523,849]", 14, 820, 523, 849)]
    output_path = write_screen_text_nodes(session, screen_index=1, nodes=nodes)
    df = pd.read_csv(output_path, encoding="utf-8-sig")
    assert output_path.name == "ui_text_nodes.csv"
    assert df["text"].tolist() == ["【新鲜山东净大葱】山东新鲜大葱"]
    assert df["resource_id"].tolist() == ["com.xunmeng.pinduoduo:id/tv_title"]

def test_write_session_rows_and_brand_raw_csv_deduplicate(tmp_path: Path):
    session = create_session(repo_root=tmp_path, brand_slug="zhangqiu_dacong", search_keyword="章丘大葱", device="127.0.0.1:16384", adb_path="adb.exe", now_text="20260416_142000")
    row = {column: "" for column in OUTPUT_COLUMNS}
    row.update({"brand_slug": "zhangqiu_dacong", "platform": "pinduoduo", "search_keyword": "章丘大葱", "session_id": session.session_id, "screen_index": 1, "card_index": 1, "raw_title": "【新鲜山东净大葱】山东新鲜大葱", "raw_price_text": "¥ 7", "raw_heat_text": "10万+人下单后3天内收到货"})
    session_csv = write_session_rows(session, [row])
    write_brand_raw_csv(session, [row])
    write_brand_raw_csv(session, [row])
    session_df = pd.read_csv(session_csv, encoding="utf-8-sig")
    brand_df = pd.read_csv(session.brand_raw_csv_path, encoding="utf-8-sig")
    assert list(session_df.columns) == OUTPUT_COLUMNS
    assert len(session_df) == 1
    assert len(brand_df) == 1
    assert brand_df.iloc[0]["raw_price_text"] == "¥ 7"
```

- [ ] **Step 2: Run the session persistence tests to verify they fail**

Run:

```powershell
pytest tests/pinduoduo/test_listing_session.py -v
```

Expected: FAIL with missing `_listing_session` symbols.

- [ ] **Step 3: Implement session persistence**

Create `scripts/pinduoduo/_listing_session.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from scripts.pinduoduo._xml_parser import TextNode, text_nodes_to_records

OUTPUT_COLUMNS = ["brand_slug", "platform", "search_keyword", "session_id", "screen_index", "card_index", "raw_title", "raw_price_text", "raw_heat_text", "raw_service_text", "source_text", "title_bounds", "card_bounds", "screenshot_path", "xml_path", "ocr_path", "capture_time", "parser_version", "notes"]
DEDUP_COLUMNS = ["session_id", "screen_index", "card_index", "raw_title"]

@dataclass(frozen=True)
class ListingCaptureSession:
    repo_root: Path
    brand_slug: str
    search_keyword: str
    session_id: str
    root: Path
    screens_root: Path
    session_csv_path: Path
    brand_raw_csv_path: Path

def current_session_stamp() -> str:
    return datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y%m%d_%H%M%S")

def _raw_root(repo_root: Path, brand_slug: str) -> Path:
    return repo_root / "data" / "brands" / brand_slug / "pipelines" / "pinduoduo" / "listings" / "01_raw"

def _read_csv_if_exists(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame(columns=OUTPUT_COLUMNS)
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return pd.read_csv(path, encoding=encoding)
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, encoding="utf-8-sig")

def create_session(*, repo_root: str | Path, brand_slug: str, search_keyword: str, device: str, adb_path: str, now_text: str | None = None, ocr_enabled: bool = False, charles_session_path: str = "", network_capture_notes: str = "") -> ListingCaptureSession:
    root_path = Path(repo_root)
    session_id = f"{now_text or current_session_stamp()}_{brand_slug}"
    raw_root = _raw_root(root_path, brand_slug)
    session_root = raw_root / "sessions" / session_id
    screens_root = session_root / "screens"
    screens_root.mkdir(parents=True, exist_ok=True)
    session = ListingCaptureSession(root_path, brand_slug, search_keyword, session_id, session_root, screens_root, session_root / "pinduoduo_listings_raw_session.csv", raw_root / "pinduoduo_listings_raw.csv")
    payload = {"brand_slug": brand_slug, "platform": "pinduoduo", "search_keyword": search_keyword, "session_id": session_id, "device": device, "adb_path": adb_path, "ocr_enabled": ocr_enabled, "charles_session_path": charles_session_path, "network_capture_notes": network_capture_notes}
    (session.root / "metadata.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return session

def screen_dir(session: ListingCaptureSession, screen_index: int) -> Path:
    path = session.screens_root / f"{screen_index:04d}"
    path.mkdir(parents=True, exist_ok=True)
    return path

def write_screen_text_nodes(session: ListingCaptureSession, *, screen_index: int, nodes: list[TextNode]) -> Path:
    output_path = screen_dir(session, screen_index) / "ui_text_nodes.csv"
    pd.DataFrame(text_nodes_to_records(nodes)).to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path

def _rows_to_frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    frame = pd.DataFrame(rows)
    for column in OUTPUT_COLUMNS:
        if column not in frame.columns:
            frame[column] = ""
    return frame[OUTPUT_COLUMNS].copy()

def write_session_rows(session: ListingCaptureSession, rows: list[dict[str, object]]) -> Path:
    frame = _rows_to_frame(rows)
    if session.session_csv_path.exists():
        frame = pd.concat([_read_csv_if_exists(session.session_csv_path), frame], ignore_index=True)
        frame = frame.drop_duplicates(subset=DEDUP_COLUMNS, keep="first")[OUTPUT_COLUMNS].copy()
    session.session_csv_path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(session.session_csv_path, index=False, encoding="utf-8-sig")
    return session.session_csv_path

def write_brand_raw_csv(session: ListingCaptureSession, rows: list[dict[str, object]]) -> Path:
    combined = pd.concat([_read_csv_if_exists(session.brand_raw_csv_path), _rows_to_frame(rows)], ignore_index=True)
    combined = combined.drop_duplicates(subset=DEDUP_COLUMNS, keep="first")[OUTPUT_COLUMNS].copy()
    session.brand_raw_csv_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(session.brand_raw_csv_path, index=False, encoding="utf-8-sig")
    return session.brand_raw_csv_path
```

- [ ] **Step 4: Run the session persistence tests to verify they pass**

Run:

```powershell
pytest tests/pinduoduo/test_listing_session.py -v
```

Expected: PASS with 3 passed tests.

- [ ] **Step 5: Commit the session persistence task**

Run:

```powershell
git add scripts/pinduoduo/_listing_session.py tests/pinduoduo/test_listing_session.py
git commit -m "feat: add pinduoduo listing session persistence"
```

## Task 3: Add ADB Wrapper

**Files:**
- Create: `scripts/pinduoduo/_adb.py`
- Create: `tests/pinduoduo/test_adb.py`

- [ ] **Step 1: Write the failing ADB wrapper tests**

Create `tests/pinduoduo/test_adb.py`:

```python
from pathlib import Path
import subprocess

import pytest

from scripts.pinduoduo._adb import AdbConfig, AdbError, check_device_online, resolve_adb_path, run_adb

def test_resolve_adb_path_uses_explicit_existing_path(tmp_path: Path):
    adb_path = tmp_path / "adb.exe"
    adb_path.write_text("", encoding="utf-8")
    assert resolve_adb_path(str(adb_path)) == adb_path

def test_resolve_adb_path_rejects_missing_explicit_path(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="ADB executable not found"):
        resolve_adb_path(str(tmp_path / "missing-adb.exe"))

def test_run_adb_returns_stdout(monkeypatch):
    calls = []
    def fake_run(command, capture_output, text, encoding, errors, check):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="ok\n", stderr="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    config = AdbConfig(adb_path=Path("adb.exe"), device="127.0.0.1:16384")
    assert run_adb(config, ["devices", "-l"]) == "ok\n"
    assert calls == [[str(Path("adb.exe")), "-s", "127.0.0.1:16384", "devices", "-l"]]

def test_run_adb_raises_adb_error(monkeypatch):
    def fake_run(command, capture_output, text, encoding, errors, check):
        raise subprocess.CalledProcessError(1, command, output="", stderr="device offline")
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(AdbError, match="device offline"):
        run_adb(AdbConfig(Path("adb.exe"), "127.0.0.1:16384"), ["devices"])

def test_check_device_online_requires_matching_device(monkeypatch):
    def fake_run_adb(config, args):
        assert args == ["devices", "-l"]
        return "List of devices attached\n127.0.0.1:16384        device product:Allen\n"
    monkeypatch.setattr("scripts.pinduoduo._adb.run_adb", fake_run_adb)
    assert check_device_online(AdbConfig(Path("adb.exe"), "127.0.0.1:16384")) is True
    assert check_device_online(AdbConfig(Path("adb.exe"), "emulator-5554")) is False
```

- [ ] **Step 2: Run the ADB wrapper tests to verify they fail**

Run:

```powershell
pytest tests/pinduoduo/test_adb.py -v
```

Expected: FAIL with missing `_adb` symbols.

- [ ] **Step 3: Implement the ADB wrapper**

Create `scripts/pinduoduo/_adb.py`:

```python
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import shutil
import subprocess

DEFAULT_MUMU_ADB_PATH = Path(r"C:\Program Files\Netease\MuMu\nx_device\12.0\shell\adb.exe")
DEFAULT_REMOTE_XML = "/sdcard/pdd_window_dump.xml"
DEFAULT_REMOTE_SCREEN = "/sdcard/pdd_screen.png"

class AdbError(RuntimeError):
    """Raised when an ADB command fails."""

@dataclass(frozen=True)
class AdbConfig:
    adb_path: Path
    device: str

def resolve_adb_path(explicit_path: str | None = None) -> Path:
    if explicit_path:
        adb_path = Path(explicit_path)
        if not adb_path.exists():
            raise FileNotFoundError(f"ADB executable not found: {adb_path}")
        return adb_path
    if DEFAULT_MUMU_ADB_PATH.exists():
        return DEFAULT_MUMU_ADB_PATH
    system_adb = shutil.which("adb")
    if system_adb:
        return Path(system_adb)
    raise FileNotFoundError("ADB executable not found. Pass --adb-path or install Android platform-tools.")

def run_adb(config: AdbConfig, args: list[str]) -> str:
    command = [str(config.adb_path), "-s", config.device, *args]
    try:
        result = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
    except subprocess.CalledProcessError as exc:
        message = (exc.stderr or exc.output or str(exc)).strip()
        raise AdbError(message) from exc
    return result.stdout

def check_device_online(config: AdbConfig) -> bool:
    output = run_adb(config, ["devices", "-l"])
    for line in output.splitlines():
        normalized = line.replace("        ", "\t")
        if line.startswith(config.device) and "\tdevice" in normalized:
            return True
    return False

def dump_window_xml(config: AdbConfig, output_path: str | Path, remote_path: str = DEFAULT_REMOTE_XML) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    run_adb(config, ["shell", "uiautomator", "dump", remote_path])
    run_adb(config, ["pull", remote_path, str(output)])
    return output

def capture_screenshot(config: AdbConfig, output_path: str | Path, remote_path: str = DEFAULT_REMOTE_SCREEN) -> Path:
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)
    run_adb(config, ["shell", "screencap", "-p", remote_path])
    run_adb(config, ["pull", remote_path, str(output)])
    return output
```

- [ ] **Step 4: Run the ADB wrapper tests to verify they pass**

Run:

```powershell
pytest tests/pinduoduo/test_adb.py -v
```

Expected: PASS with 5 passed tests.

- [ ] **Step 5: Commit the ADB wrapper task**

Run:

```powershell
git add scripts/pinduoduo/_adb.py tests/pinduoduo/test_adb.py
git commit -m "feat: add pinduoduo ADB wrapper"
```

## Task 4: Add Manual Capture CLI

**Files:**
- Create: `scripts/pinduoduo/01_capture_listings_manual.py`
- Create: `tests/pinduoduo/test_capture_cli.py`

- [ ] **Step 1: Write the failing CLI tests**

Create `tests/pinduoduo/test_capture_cli.py`:

```python
import importlib
from pathlib import Path

import pandas as pd

cli = importlib.import_module("scripts.pinduoduo.01_capture_listings_manual")

SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="【新鲜山东净大葱】山东新鲜大葱" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,820][523,849]" />
  <node index="2" text="10万+人下单后3天内收到货" resource-id="" class="android.widget.TextView" bounds="[14,859][276,884]" />
  <node index="3" text="¥" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,904][29,928]" />
  <node index="4" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,894][48,931]" />
</node></hierarchy>
"""

def test_parse_args_uses_expected_defaults(tmp_path: Path):
    args = cli.parse_args(["--brand-slug", "zhangqiu_dacong", "--search-keyword", "章丘大葱", "--repo-root", str(tmp_path)])
    assert args.brand_slug == "zhangqiu_dacong"
    assert args.search_keyword == "章丘大葱"
    assert args.device == "127.0.0.1:16384"
    assert args.repo_root == str(tmp_path)

def test_capture_one_screen_writes_evidence_and_rows(monkeypatch, tmp_path: Path):
    session = cli.create_session(repo_root=tmp_path, brand_slug="zhangqiu_dacong", search_keyword="章丘大葱", device="127.0.0.1:16384", adb_path="adb.exe", now_text="20260416_142000")
    adb_config = cli.AdbConfig(adb_path=Path("adb.exe"), device="127.0.0.1:16384")
    def fake_capture_screenshot(config, output_path):
        Path(output_path).write_bytes(b"png")
        return Path(output_path)
    def fake_dump_window_xml(config, output_path):
        Path(output_path).write_text(SAMPLE_XML, encoding="utf-8")
        return Path(output_path)
    monkeypatch.setattr(cli, "capture_screenshot", fake_capture_screenshot)
    monkeypatch.setattr(cli, "dump_window_xml", fake_dump_window_xml)
    count = cli.capture_one_screen(session=session, adb_config=adb_config, screen_index=1)
    assert count == 1
    assert (session.screens_root / "0001" / "screen.png").exists()
    assert (session.screens_root / "0001" / "window.xml").exists()
    assert (session.screens_root / "0001" / "ui_text_nodes.csv").exists()
    session_df = pd.read_csv(session.session_csv_path, encoding="utf-8-sig")
    brand_df = pd.read_csv(session.brand_raw_csv_path, encoding="utf-8-sig")
    assert session_df["raw_title"].tolist() == ["【新鲜山东净大葱】山东新鲜大葱"]
    assert brand_df["raw_price_text"].tolist() == ["¥ 7"]
```

- [ ] **Step 2: Run the CLI tests to verify they fail**

Run:

```powershell
pytest tests/pinduoduo/test_capture_cli.py -v
```

Expected: FAIL with missing CLI module.

- [ ] **Step 3: Implement the manual capture CLI**

Create `scripts/pinduoduo/01_capture_listings_manual.py`:

```python
from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from scripts.pinduoduo._adb import AdbConfig, capture_screenshot, check_device_online, dump_window_xml, resolve_adb_path
from scripts.pinduoduo._listing_session import ListingCaptureSession, create_session, screen_dir, write_brand_raw_csv, write_screen_text_nodes, write_session_rows
from scripts.pinduoduo._xml_parser import extract_listing_cards, extract_text_nodes

DEFAULT_DEVICE = "127.0.0.1:16384"

def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Capture Pinduoduo listing-page evidence from the current emulator screen.")
    parser.add_argument("--brand-slug", required=True, help="Brand slug, for example zhangqiu_dacong.")
    parser.add_argument("--search-keyword", required=True, help="Keyword already searched in Pinduoduo.")
    parser.add_argument("--repo-root", default=".", help="Repository root. Defaults to current directory.")
    parser.add_argument("--device", default=DEFAULT_DEVICE, help="ADB device serial. Defaults to MuMu local port.")
    parser.add_argument("--adb-path", default="", help="Explicit adb.exe path. Defaults to MuMu path or PATH lookup.")
    return parser.parse_args(argv)

def _now_iso() -> str:
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")

def _relative_to_repo(path: Path, repo_root: Path) -> str:
    try:
        return str(path.relative_to(repo_root)).replace("\\", "/")
    except ValueError:
        return str(path).replace("\\", "/")

def capture_one_screen(*, session: ListingCaptureSession, adb_config: AdbConfig, screen_index: int) -> int:
    current_screen_dir = screen_dir(session, screen_index)
    screenshot_path = capture_screenshot(adb_config, current_screen_dir / "screen.png")
    xml_path = dump_window_xml(adb_config, current_screen_dir / "window.xml")
    nodes = extract_text_nodes(xml_path.read_text(encoding="utf-8"))
    write_screen_text_nodes(session, screen_index=screen_index, nodes=nodes)
    cards = extract_listing_cards(
        nodes,
        brand_slug=session.brand_slug,
        search_keyword=session.search_keyword,
        session_id=session.session_id,
        screen_index=screen_index,
        screenshot_path=_relative_to_repo(screenshot_path, session.repo_root),
        xml_path=_relative_to_repo(xml_path, session.repo_root),
        capture_time=_now_iso(),
    )
    write_session_rows(session, cards)
    write_brand_raw_csv(session, cards)
    return len(cards)

def run_interactive(args: argparse.Namespace) -> None:
    adb_path = resolve_adb_path(args.adb_path or None)
    adb_config = AdbConfig(adb_path=adb_path, device=args.device)
    if not check_device_online(adb_config):
        raise SystemExit(f"ADB device is not online: {args.device}. Run `{adb_path} devices -l` and check the serial.")
    session = create_session(repo_root=args.repo_root, brand_slug=args.brand_slug, search_keyword=args.search_keyword, device=args.device, adb_path=str(adb_path))
    print("请确认模拟器已停留在拼多多商品列表页。")
    print("按 Enter 采集当前屏，输入 q 结束。")
    print(f"Session: {session.session_id}")
    screen_index = 1
    while True:
        command = input(f"[screen {screen_index:04d}] Enter=采集, q=结束: ").strip().lower()
        if command == "q":
            break
        count = capture_one_screen(session=session, adb_config=adb_config, screen_index=screen_index)
        print(f"已采集 screen {screen_index:04d}: {count} 条商品候选。请手动滚动到下一屏。")
        screen_index += 1
    print(f"Session CSV: {session.session_csv_path}")
    print(f"Brand raw CSV: {session.brand_raw_csv_path}")

def main() -> None:
    run_interactive(parse_args())

if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run the CLI tests to verify they pass**

Run:

```powershell
pytest tests/pinduoduo/test_capture_cli.py -v
```

Expected: PASS with 2 passed tests.

- [ ] **Step 5: Commit the manual capture CLI task**

Run:

```powershell
git add scripts/pinduoduo/01_capture_listings_manual.py tests/pinduoduo/test_capture_cli.py
git commit -m "feat: add pinduoduo manual listing capture CLI"
```

## Task 5: Add Pinduoduo Pipeline Documentation

**Files:**
- Create: `docs/pipeline_flow/pinduoduo_pipeline.md`
- Modify: `README.md`

- [ ] **Step 1: Create the Pinduoduo pipeline document**

Create `docs/pipeline_flow/pinduoduo_pipeline.md`:

```markdown
# 拼多多数据流程

拼多多第一版流程只覆盖搜索结果列表页。用户在安卓模拟器中手动登录、搜索和滚动，脚本负责按屏采集当前可见内容，并保存可复核证据。

## 阶段说明

- `listings/01_raw/sessions/<session_id>/`：一次半自动采集的证据包，包含每屏截图、UI XML、UI 文本节点 CSV 和 session 级 raw CSV。
- `listings/01_raw/pinduoduo_listings_raw.csv`：品牌级列表页 raw 汇总文件，供后续清洗读取。
- `listings/02_clean/`：后续清洗输出目录，第一版采集脚本不写入。
- `listings/03_targets/`：后续商品详情页或评论目标表目录，第一版采集脚本不写入。

## 手动采集流程

1. 打开 MuMu 模拟器，确认拼多多已登录。
2. 在拼多多中搜索品牌关键词，例如 `章丘大葱`。
3. 停留在商品列表页。
4. 运行采集脚本：

```powershell
python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

5. 每次按 Enter 采集当前屏。
6. 采集完成后手动滚动到下一屏，再按 Enter。
7. 输入 `q` 结束 session。

## 证据链

每屏至少保存 `screen.png`、`window.xml`、`ui_text_nodes.csv`。OCR 未配置时流程仍可运行。Charles 抓包只作为旁路观察资料，不是第一版主流程依赖。
```

- [ ] **Step 2: Add README run command**

Append this section to `README.md`:

```markdown
## 拼多多半自动列表采集

拼多多第一版采集依赖安卓模拟器中的可见列表页。先在 MuMu 模拟器中打开拼多多、登录并搜索目标关键词，然后运行：

```powershell
python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

脚本每次按 Enter 采集当前屏，用户手动滚动到下一屏。输出位于 `data/brands/<brand_slug>/pipelines/pinduoduo/listings/01_raw/`。
```

- [ ] **Step 3: Commit the documentation task**

Run:

```powershell
git add docs/pipeline_flow/pinduoduo_pipeline.md README.md
git commit -m "docs: document pinduoduo manual capture flow"
```

## Task 6: Run Automated Verification

**Files:**
- Modify: `docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md`

- [ ] **Step 1: Run all Pinduoduo tests**

Run:

```powershell
pytest tests/pinduoduo -v
```

Expected: PASS with all Pinduoduo tests passing.

- [ ] **Step 2: Run Taobao tests to check unrelated pipeline stability**

Run:

```powershell
pytest tests/taobao -v
```

Expected: Existing Taobao tests keep their current pass/fail state. If they fail due to pre-existing encoding or syntax issues, record the failure command and first failing test in the verification notes without changing Taobao files.

- [ ] **Step 3: Record automated verification notes in this plan**

Append a `## Verification Notes` section to this plan. Record the exact result of `pytest tests/pinduoduo -v`, including the total test count reported by pytest. Record the exact result of `pytest tests/taobao -v`; if it fails, include the first failing test name and the first error line shown by pytest.

- [ ] **Step 4: Commit automated verification notes**

Run:

```powershell
git add docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md
git commit -m "chore: record pinduoduo capture verification"
```

## Task 7: Run Live MuMu Capture Verification

**Files:**
- Modify: `docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md`
- Create: `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/metadata.json`
- Create: `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/screens/0001/screen.png`
- Create: `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/screens/0001/window.xml`
- Create: `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/screens/0001/ui_text_nodes.csv`
- Create: `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/sessions/<session_id>/pinduoduo_listings_raw_session.csv`
- Create: `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv`

- [ ] **Step 1: Confirm the emulator is visible**

Run:

```powershell
& 'C:\Program Files\Netease\MuMu\nx_device\12.0\shell\adb.exe' devices -l
```

Expected: output includes `127.0.0.1:16384        device`.

- [ ] **Step 2: Ask the user to place the emulator on the listing page**

Say:

```text
请在 MuMu 里确认拼多多仍停留在“章丘大葱”商品列表页。我会采一屏验证，然后你可以决定是否继续采多屏。
```

- [ ] **Step 3: Run one-screen manual capture**

Run:

```powershell
python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

At the first prompt, press Enter once. At the second prompt, enter `q`.

Expected:

- `screen.png` exists for screen `0001`.
- `window.xml` exists for screen `0001`.
- `ui_text_nodes.csv` exists for screen `0001`.
- `pinduoduo_listings_raw_session.csv` exists.
- `pinduoduo_listings_raw.csv` exists.

- [ ] **Step 4: Spot-check generated raw CSV**

Run:

```powershell
Get-Content data\brands\zhangqiu_dacong\pipelines\pinduoduo\listings\01_raw\pinduoduo_listings_raw.csv -TotalCount 5
```

Expected: header row includes `raw_title`, `raw_price_text`, `raw_heat_text`, `screenshot_path`, and `xml_path`; at least one data row has a visible Pinduoduo product title.

- [ ] **Step 5: Record live verification notes in this plan**

Append a `## Live MuMu Verification Notes` section to this plan. Include the `adb devices -l` status for `127.0.0.1:16384`, the session id printed by the CLI, the generated session directory path, and the number of data rows in `pinduoduo_listings_raw.csv` after the one-screen capture.

- [ ] **Step 6: Commit live verification notes and generated sample evidence**

Run:

```powershell
git add docs/superpowers/plans/2026-04-16-pinduoduo-listing-manual-capture.md data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw
git commit -m "test: verify pinduoduo manual capture with MuMu"
```

If screenshots are too large for repository policy, commit CSV/XML evidence and record that screenshot files were left untracked.
