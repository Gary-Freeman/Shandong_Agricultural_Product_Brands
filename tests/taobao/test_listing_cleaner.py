from __future__ import annotations

import tempfile
from pathlib import Path
import unittest

import pandas as pd

from scripts.taobao._listing_cleaner import CleanerConfig, build_clean_outputs, estimate_sales


class EstimateSalesTests(unittest.TestCase):
    def test_estimate_sales_uses_legacy_midpoint_rules(self) -> None:
        self.assertEqual(estimate_sales("1万人付款"), 15000)
        self.assertEqual(estimate_sales("1.2万+人付款"), 12500)
        self.assertEqual(estimate_sales("356+人付款"), 406)
        self.assertEqual(estimate_sales("89+人付款"), 89)
        self.assertEqual(estimate_sales("356人付款"), 356)


class BuildCleanOutputsTests(unittest.TestCase):
    def test_build_clean_outputs_deduplicates_and_filters_noise(self) -> None:
        raw_df = pd.DataFrame(
            [
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "A店",
                    "产品名称": "山东章丘大葱新鲜铁杆大葱",
                    "产品价格": "¥12.80",
                    "付款人数": "1.2万+人付款",
                    "商品id": "10001.0",
                    "商品链接": "https://detail.tmall.com/item.htm?id=10001",
                },
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "A店重复",
                    "产品名称": "山东章丘大葱新鲜铁杆大葱",
                    "产品价格": "¥13.80",
                    "付款人数": "5000+人付款",
                    "商品id": "10001",
                    "商品链接": "https://detail.tmall.com/item.htm?id=10001",
                },
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "B店",
                    "产品名称": "章丘大葱礼盒装甜脆鲜葱",
                    "产品价格": "29.90元",
                    "付款人数": "356+人付款",
                    "商品id": "",
                    "商品链接": "https://item.taobao.com/item.htm?id=20002",
                },
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "种子店",
                    "产品名称": "章丘大葱种子四季高产",
                    "产品价格": "¥8.80",
                    "付款人数": "2000+人付款",
                    "商品id": "30003",
                    "商品链接": "https://item.taobao.com/item.htm?id=30003",
                },
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "其他葱型店",
                    "产品名称": "章丘鸡腿葱脆甜新鲜",
                    "产品价格": "¥18.00",
                    "付款人数": "600人付款",
                    "商品id": "40004",
                    "商品链接": "https://item.taobao.com/item.htm?id=40004",
                },
                {
                    "关键词": "章丘大葱",
                    "店铺名称": "普通蔬菜店",
                    "产品名称": "山东大葱新鲜直发",
                    "产品价格": "¥9.90",
                    "付款人数": "88人付款",
                    "商品id": "50005",
                    "商品链接": "https://item.taobao.com/item.htm?id=50005",
                },
            ]
        )

        config = CleanerConfig(
            keyword_a="章丘",
            keyword_b="大葱",
            exact_phrase="章丘大葱",
            keyword_a_alias="has_zhangqiu",
            keyword_b_alias="has_dacong",
            sales_flag_alias="sales_gt_10",
            min_sales=10,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            clean_dir = Path(tmpdir)
            full_df, analysis_df = build_clean_outputs(raw_df, config, output_dir=clean_dir)

            self.assertTrue((clean_dir / "taobao_cleaned_full.csv").exists())
            self.assertTrue((clean_dir / "taobao_analysis_sample.csv").exists())

            self.assertEqual(len(full_df), 5)
            self.assertEqual(
                list(analysis_df["产品名称"]),
                [
                    "山东章丘大葱新鲜铁杆大葱",
                    "章丘大葱礼盒装甜脆鲜葱",
                ],
            )
            self.assertEqual(analysis_df.iloc[0]["sales_num_processed"], 12500)
            self.assertEqual(analysis_df.iloc[1]["sales_num_processed"], 406)
            self.assertEqual(analysis_df.iloc[1]["item_key"], "20002")
            self.assertEqual(analysis_df.iloc[0]["has_zhangqiu"], 1)
            self.assertEqual(analysis_df.iloc[0]["has_dacong"], 1)
            self.assertEqual(analysis_df.iloc[0]["sales_gt_10"], 1)
            self.assertEqual(analysis_df.iloc[0]["contains_exact_phrase"], 1)

            seed_row = full_df.loc[full_df["产品名称"] == "章丘大葱种子四季高产"].iloc[0]
            other_type_row = full_df.loc[full_df["产品名称"] == "章丘鸡腿葱脆甜新鲜"].iloc[0]
            self.assertEqual(seed_row["is_seed"], 1)
            self.assertEqual(other_type_row["is_other_scallion_type"], 1)


if __name__ == "__main__":
    unittest.main()
