from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path
import unittest

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_PATH = REPO_ROOT / "scripts/taobao/02_clean_zhangqiu_dacong_listings.py"


def load_entrypoint_module():
    spec = importlib.util.spec_from_file_location("zhangqiu_cleaner_entrypoint", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class ZhangqiuCleanerEntrypointTests(unittest.TestCase):
    def test_default_paths_point_to_current_pipeline_directories(self) -> None:
        module = load_entrypoint_module()

        input_path, output_dir = module.default_paths(REPO_ROOT)

        self.assertEqual(
            input_path,
            REPO_ROOT
            / "data/brands/zhangqiu_dacong/pipelines/taobao/listings/01_raw/taobao_listings_raw.csv",
        )
        self.assertEqual(
            output_dir,
            REPO_ROOT
            / "data/brands/zhangqiu_dacong/pipelines/taobao/listings/02_clean",
        )

    def test_build_config_uses_zhangqiu_dacong_legacy_labels(self) -> None:
        module = load_entrypoint_module()

        config = module.build_config()

        self.assertEqual(config.keyword_a, "章丘")
        self.assertEqual(config.keyword_b, "大葱")
        self.assertEqual(config.exact_phrase, "章丘大葱")
        self.assertEqual(config.keyword_a_alias, "has_zhangqiu")
        self.assertEqual(config.keyword_b_alias, "has_dacong")
        self.assertEqual(config.sales_flag_alias, "sales_gt_10")
        self.assertEqual(config.min_sales, 10)
        self.assertFalse(config.exclude_seed_from_sample)
        self.assertFalse(config.exclude_other_scallion_type_from_sample)

    def test_cleaner_writes_expected_outputs_to_supplied_directory(self) -> None:
        module = load_entrypoint_module()
        raw_df = pd.DataFrame(
            [
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "A店",
                    "产品名称": "山东章丘大葱新鲜铁杆大葱",
                    "产品价格": "¥12.80",
                    "付款人数": "300+人付款",
                    "商品id": "10001",
                    "商品链接": "https://detail.tmall.com/item.htm?id=10001",
                },
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "种子店",
                    "产品名称": "章丘大葱种子四季高产",
                    "产品价格": "¥8.80",
                    "付款人数": "2000+人付款",
                    "商品id": "20002",
                    "商品链接": "https://item.taobao.com/item.htm?id=20002",
                },
            ]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            temp_root = Path(tmpdir)
            input_path = temp_root / "taobao_listings_raw.csv"
            output_dir = temp_root / "02_clean"
            raw_df.to_csv(input_path, index=False, encoding="utf-8-sig")

            result = module.clean_zhangqiu_dacong_listings(input_path, output_dir)

            self.assertEqual(result.full_records, 2)
            self.assertEqual(result.sample_records, 2)
            self.assertTrue((output_dir / "taobao_cleaned_full.csv").exists())
            self.assertTrue((output_dir / "taobao_analysis_sample.csv").exists())


if __name__ == "__main__":
    unittest.main()
