from __future__ import annotations

import io
from pathlib import Path
import re

import pandas as pd


SUMMARY_COLUMNS = [
    "target_id",
    "detail_session_id",
    "capture_count",
    "xml_success_count",
    "screenshot_count",
    "merged_title",
    "price_text",
    "seller_text",
    "sales_text",
    "review_count_text",
    "photo_review_text",
    "origin_text",
    "origin_evidence_source",
    "origin_evidence_screen",
    "has_local_origin_evidence",
    "verification_status",
    "verification_notes",
]

_PRICE_SYMBOLS = ("¥", "￥")
_NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")
_TITLE_MARKERS = (
    "土豆",
    "马铃薯",
    "黄皮",
    "黄心",
    "新鲜",
    "现挖",
    "当季蔬菜",
    "石榴",
    "猕猴桃",
    "蓝莓",
    "大葱",
    "黑猪",
)
_TITLE_STOP_MARKERS = (
    "坏了包赔",
    "缺重包退",
    "包邮",
    "商品评价",
    "精选晒图",
    "店铺保障",
    "产地",
    "是否为",
    "包装方式",
    "已拼",
    "人说",
    "买过",
)
_SELLER_MARKERS = ("食品铺", "旗舰店", "专营店", "企业店", "官方店", "农场", "合作社", "店")
_SELLER_NOISE_TEXTS = {"店铺", "进店", "店铺保障", "收藏", "客服"}
_SALES_MARKERS = ("已拼", "人想拼", "想拼", "本店已拼", "全店总售")
_LOCAL_ORIGIN_MARKERS = ("滕州", "枣庄")


def read_csv_auto(path: str | Path) -> pd.DataFrame:
    csv_path = Path(path)
    raw_bytes = csv_path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            text = raw_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
        return pd.read_csv(io.StringIO(text), keep_default_na=False)
    raise UnicodeDecodeError("csv", raw_bytes, 0, len(raw_bytes), "unable to decode CSV")


def _clean_text(value: object) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).replace("\u3000", " ")).strip()


def _texts_from_nodes_csv(path: Path) -> list[str]:
    if not path.exists():
        return []
    frame = read_csv_auto(path)
    if "text" not in frame.columns:
        return []
    return [_clean_text(value) for value in frame["text"].tolist() if _clean_text(value)]


def _capture_dirs(session_root: Path) -> list[Path]:
    captures_root = Path(session_root) / "captures"
    if not captures_root.exists():
        return []
    return sorted([path for path in captures_root.iterdir() if path.is_dir()], key=lambda path: path.name)


def _collect_capture_texts(session_root: Path) -> list[tuple[str, list[str]]]:
    rows: list[tuple[str, list[str]]] = []
    for capture_dir in _capture_dirs(session_root):
        rows.append((capture_dir.name, _texts_from_nodes_csv(capture_dir / "ui_text_nodes.csv")))
    return rows


def _first_matching(texts: list[str], predicate) -> str:
    for text in texts:
        if predicate(text):
            return text
    return ""


def _compose_price(texts: list[str]) -> str:
    for index, text in enumerate(texts):
        if text in _PRICE_SYMBOLS and index + 1 < len(texts) and _NUMBER_RE.fullmatch(texts[index + 1]):
            return f"{text} {texts[index + 1]}"
        if re.search(r"[¥￥]\s*\d+(?:\.\d+)?", text):
            return text
    return ""


def _looks_like_title_start(text: str) -> bool:
    if len(text) < 8:
        return False
    if any(marker in text for marker in _TITLE_STOP_MARKERS):
        return False
    return any(marker in text for marker in _TITLE_MARKERS)


def _looks_like_title_continuation(text: str) -> bool:
    if len(text) < 2 or len(text) > 14:
        return False
    if any(marker in text for marker in _TITLE_STOP_MARKERS):
        return False
    if any(marker in text for marker in _SELLER_MARKERS):
        return False
    if re.search(r"\d", text):
        return False
    return True


def _merge_title(texts: list[str]) -> str:
    for index, text in enumerate(texts):
        if not _looks_like_title_start(text):
            continue
        parts = [text]
        for next_text in texts[index + 1 :]:
            if _looks_like_title_continuation(next_text):
                parts.append(next_text)
                continue
            break
        return "".join(parts)
    return ""


def _origin_from_texts(capture_texts: list[tuple[str, list[str]]]) -> tuple[str, str, str, str]:
    for capture_name, texts in capture_texts:
        for index, text in enumerate(texts):
            if text == "产地" and index + 1 < len(texts):
                origin_text = texts[index + 1]
                source = "xml_full_text" if origin_text else ""
                has_local = "1" if any(marker in origin_text for marker in _LOCAL_ORIGIN_MARKERS) else "0"
                notes = "截图字段可能省略，XML 节点包含完整产地" if source else ""
                return origin_text, source, capture_name, has_local, notes
    for capture_name, texts in capture_texts:
        for text in texts:
            if any(marker in text for marker in _LOCAL_ORIGIN_MARKERS):
                return text, "xml_full_text", capture_name, "1", "XML 节点包含本地地理词"
    return "", "", "", "0", "未找到本地地理证据"


def _unique_join(values: list[str]) -> str:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if not value or value in seen:
            continue
        seen.add(value)
        result.append(value)
    return " | ".join(result)


def _normalize_sales_text(text: str) -> str:
    text = text.lstrip("# ").strip()
    if "，" in text:
        text = text.split("，", 1)[0].strip()
    if "," in text:
        text = text.split(",", 1)[0].strip()
    return text


def _looks_like_sales_text(text: str) -> bool:
    if not any(marker in text for marker in _SALES_MARKERS):
        return False
    if not re.search(r"\d", text):
        return False
    return len(text) <= 24


def _looks_like_seller(text: str) -> bool:
    if text in _SELLER_NOISE_TEXTS:
        return False
    if len(text) < 4:
        return False
    if any(marker in text for marker in _TITLE_STOP_MARKERS):
        return False
    return any(marker in text for marker in _SELLER_MARKERS)


def _summarize_group(*, target_id: str, session_id: str, session_root: Path) -> dict[str, str]:
    capture_dirs = _capture_dirs(session_root)
    capture_texts = _collect_capture_texts(session_root)
    all_texts = [text for _, texts in capture_texts for text in texts]
    xml_success_count = sum(1 for path in capture_dirs if (path / "window.xml").exists() and not (path / "xml_error.txt").exists())
    screenshot_count = sum(1 for path in capture_dirs if (path / "screen.png").exists())

    origin_text, origin_source, origin_screen, has_local, origin_notes = _origin_from_texts(capture_texts)
    sales_values = [_normalize_sales_text(text) for text in all_texts if _looks_like_sales_text(text)]
    review_count = _first_matching(all_texts, lambda text: text.startswith("商品评价"))
    photo_review = _first_matching(all_texts, lambda text: text.startswith("精选晒图"))
    seller = _first_matching(all_texts, _looks_like_seller)
    status = "keep_verified" if has_local == "1" else "manual_review_needed"

    return {
        "target_id": target_id,
        "detail_session_id": session_id,
        "capture_count": str(len(capture_dirs)),
        "xml_success_count": str(xml_success_count),
        "screenshot_count": str(screenshot_count),
        "merged_title": _merge_title(all_texts),
        "price_text": _compose_price(all_texts),
        "seller_text": seller,
        "sales_text": _unique_join(sales_values),
        "review_count_text": review_count,
        "photo_review_text": photo_review,
        "origin_text": origin_text,
        "origin_evidence_source": origin_source,
        "origin_evidence_screen": origin_screen,
        "has_local_origin_evidence": has_local,
        "verification_status": status,
        "verification_notes": origin_notes,
    }


def summarize_detail_sessions(*, brand_slug: str, details_raw_dir: Path, output_path: Path) -> Path:
    details_raw_dir = Path(details_raw_dir)
    output_path = Path(output_path)
    raw_path = details_raw_dir / "pinduoduo_detail_raw.csv"
    if not raw_path.exists():
        rows: list[dict[str, str]] = []
    else:
        raw_df = read_csv_auto(raw_path)
        if raw_df.empty:
            rows = []
        else:
            if "brand_slug" in raw_df.columns:
                raw_df = raw_df.loc[raw_df["brand_slug"].astype(str).eq(brand_slug)].copy()
            rows = []
            group_columns = ["target_id", "detail_session_id"]
            for (target_id, session_id), _group in raw_df.groupby(group_columns, sort=False):
                session_root = details_raw_dir / "sessions" / str(session_id)
                rows.append(_summarize_group(target_id=str(target_id), session_id=str(session_id), session_root=session_root))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows, columns=SUMMARY_COLUMNS).to_csv(output_path, index=False, encoding="utf-8-sig")
    return output_path
