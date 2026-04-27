from __future__ import annotations

import importlib.util
from pathlib import Path


MODULE_PATH = Path(__file__).resolve().parents[2] / "scripts/taobao/08_build_comment_theme_summary_core.py"


def load_core_module():
    spec = importlib.util.spec_from_file_location("tests.taobao.comment_theme_summary_core_module", MODULE_PATH)
    assert spec is not None
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_classify_comment_theme_assigns_quality_and_logistics_tags():
    core = load_core_module()

    assert core.classify_comment_theme("葱很新鲜，口感很好") == ["quality", "taste"]
    assert core.classify_comment_theme("物流很快，包装完整") == ["logistics", "packaging"]


def test_build_brand_summary_counts_theme_frequency():
    core = load_core_module()

    comment_master_rows = [
        {"brand_slug": "zhangqiu_dacong", "brand_name": "章丘大葱", "platform": "taobao", "comment_text": "葱很新鲜，口感很好"},
        {"brand_slug": "zhangqiu_dacong", "brand_name": "章丘大葱", "platform": "taobao", "comment_text": "物流很快，包装完整"},
    ]

    summary = core.build_brand_summary_rows(comment_master_rows)

    assert summary[0]["comment_count"] == "2"
    assert summary[0]["top_themes"] == "logistics|packaging|quality|taste"
