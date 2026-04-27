from __future__ import annotations

import csv
from pathlib import Path
import re


THEME_RULES = {
    "quality": ("新鲜", "质量", "品质"),
    "taste": ("口感", "好吃", "味道"),
    "price": ("便宜", "划算", "价格"),
    "logistics": ("物流", "发货", "到货"),
    "service": ("客服", "服务", "态度"),
    "packaging": ("包装", "破损", "完整"),
    "origin": ("章丘", "山东", "产地"),
}

THEME_SUMMARY_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "comment_id",
    "comment_text",
    "themes",
]

BRAND_SUMMARY_COLUMNS = [
    "brand_slug",
    "brand_name",
    "platform",
    "comment_count",
    "top_themes",
]


def clean_text(value: object) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip()


def read_csv_rows(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            return []
        reader.fieldnames = [clean_text(field) for field in reader.fieldnames]
        return [{clean_text(key): clean_text(value) for key, value in row.items() if key is not None} for row in reader]


def write_csv_rows(path: str | Path, fieldnames: list[str], rows: list[dict[str, str]]) -> Path:
    output_path = Path(path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})
    return output_path


def classify_comment_theme(comment_text: str) -> list[str]:
    text = clean_text(comment_text)
    themes: list[str] = []
    for theme, keywords in THEME_RULES.items():
        if any(keyword in text for keyword in keywords):
            themes.append(theme)
    return themes


def build_theme_summary_rows(comment_master_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for row in comment_master_rows:
        themes = classify_comment_theme(row.get("comment_text", ""))
        rows.append(
            {
                "brand_slug": clean_text(row.get("brand_slug", "")),
                "brand_name": clean_text(row.get("brand_name", "")),
                "platform": clean_text(row.get("platform", "")),
                "comment_id": clean_text(row.get("comment_id", "")),
                "comment_text": clean_text(row.get("comment_text", "")),
                "themes": "|".join(themes),
            }
        )
    return rows


def build_brand_summary_rows(comment_master_rows: list[dict[str, str]]) -> list[dict[str, str]]:
    if not comment_master_rows:
        return []
    theme_counts: dict[str, int] = {}
    for row in comment_master_rows:
        for theme in classify_comment_theme(row.get("comment_text", "")):
            theme_counts[theme] = theme_counts.get(theme, 0) + 1

    ordered = [item[0] for item in sorted(theme_counts.items(), key=lambda item: (-item[1], item[0]))]
    first = comment_master_rows[0]
    return [
        {
            "brand_slug": clean_text(first.get("brand_slug", "")),
            "brand_name": clean_text(first.get("brand_name", "")),
            "platform": clean_text(first.get("platform", "")),
            "comment_count": str(len(comment_master_rows)),
            "top_themes": "|".join(ordered),
        }
    ]


def build_theme_outputs(*, comment_master_csv: str | Path, output_root: str | Path) -> dict[str, Path]:
    comment_master_rows = read_csv_rows(comment_master_csv)
    theme_summary_rows = build_theme_summary_rows(comment_master_rows)
    brand_summary_rows = build_brand_summary_rows(comment_master_rows)
    root = Path(output_root)
    theme_summary_csv = write_csv_rows(
        root / "theme_summary" / "taobao_comment_theme_summary.csv",
        THEME_SUMMARY_COLUMNS,
        theme_summary_rows,
    )
    brand_summary_csv = write_csv_rows(
        root / "delivery" / "brand_comment_summary.csv",
        BRAND_SUMMARY_COLUMNS,
        brand_summary_rows,
    )
    return {
        "theme_summary_csv": theme_summary_csv,
        "brand_summary_csv": brand_summary_csv,
    }
