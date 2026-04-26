from __future__ import annotations

import tempfile
from pathlib import Path
import unittest

import pandas as pd

from scripts.taobao._single_brand_sales_study import rebuild_analysis_sample


class SingleBrandSalesStudyTest(unittest.TestCase):
    def test_single_brand_sales_study_module_declares_legacy_status(self) -> None:
        content = Path("scripts/taobao/_single_brand_sales_study.py").read_text(encoding="utf-8")

        self.assertIn("legacy", content.lower())
        self.assertIn("不再作为当前评价研究主线继续扩展", content)

    def test_rebuild_analysis_sample_keeps_real_zhangqiu_item_and_filters_noise(self) -> None:
        input_df = pd.DataFrame(
            [
                {
                    "\u4ea7\u54c1\u540d\u79f0": "\u5c71\u4e1c\u7ae0\u4e18\u5927\u8471\u65b0\u9c9c\u94c1\u6746\u5927\u8471",
                    "\u5546\u54c1id": "10001.0",
                    "\u5546\u54c1\u94fe\u63a5": "https://detail.tmall.com/item.htm?id=10001",
                    "\u4ea7\u54c1\u4ef7\u683c": "\u00a512.80",
                    "\u4ed8\u6b3e\u4eba\u6570": "12\u4e07+\u4eba\u4ed8\u6b3e",
                    "price_num": "",
                    "sales_num_processed": 120000,
                },
                {
                    "\u4ea7\u54c1\u540d\u79f0": "\u7ae0\u4e18\u5927\u8471\u65b0\u9c9c\u7eff\u53f6\u5927\u8471",
                    "\u5546\u54c1id": "10005",
                    "\u5546\u54c1\u94fe\u63a5": "https://detail.tmall.com/item.htm?id=10005",
                    "\u4ea7\u54c1\u4ef7\u683c": "\u00a511.50",
                    "\u4ed8\u6b3e\u4eba\u6570": "12\u4e07+\u4eba\u4ed8\u6b3e",
                    "price_num": 11.5,
                    "sales_num_processed": "",
                },
                {
                    "\u4ea7\u54c1\u540d\u79f0": "\u7ae0\u4e18\u5927\u8471\u80b2\u82d7\u79cd\u5b50",
                    "\u5546\u54c1id": "10002",
                    "\u5546\u54c1\u94fe\u63a5": "https://detail.tmall.com/item.htm?id=10002",
                    "\u4ea7\u54c1\u4ef7\u683c": "\u00a58.80",
                    "\u4ed8\u6b3e\u4eba\u6570": "5\u4e07+\u4eba\u4ed8\u6b3e",
                    "is_seed": 1,
                },
                {
                    "\u4ea7\u54c1\u540d\u79f0": "\u5c71\u4e1c\u5c0f\u9999\u8471",
                    "\u5546\u54c1id": "10003",
                    "\u5546\u54c1\u94fe\u63a5": "https://detail.tmall.com/item.htm?id=10003",
                    "\u4ea7\u54c1\u4ef7\u683c": "\u00a59.80",
                    "\u4ed8\u6b3e\u4eba\u6570": "20\u4e07+\u4eba\u4ed8\u6b3e",
                    "is_other_scallion_type": 1,
                },
                {
                    "\u4ea7\u54c1\u540d\u79f0": "\u5c71\u4e1c\u5927\u8471",
                    "\u5546\u54c1id": "10004",
                    "\u5546\u54c1\u94fe\u63a5": "https://detail.tmall.com/item.htm?id=10004",
                    "\u4ea7\u54c1\u4ef7\u683c": "\u00a57.80",
                    "\u4ed8\u6b3e\u4eba\u6570": "50+\u4eba\u4ed8\u6b3e",
                },
            ]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            input_path = Path(tmpdir) / "input.csv"
            output_path = Path(tmpdir) / "output.csv"
            input_df.to_csv(input_path, index=False, encoding="utf-8-sig")

            sample_df = rebuild_analysis_sample(input_path, output_path)

            self.assertTrue(output_path.exists())
            self.assertEqual(
                list(sample_df["\u4ea7\u54c1\u540d\u79f0"]),
                [
                    "\u7ae0\u4e18\u5927\u8471\u65b0\u9c9c\u7eff\u53f6\u5927\u8471",
                    "\u5c71\u4e1c\u7ae0\u4e18\u5927\u8471\u65b0\u9c9c\u94c1\u6746\u5927\u8471",
                ],
            )
            self.assertLessEqual(sample_df.iloc[0]["price_num"], sample_df.iloc[1]["price_num"])
            self.assertEqual(sample_df.iloc[0]["sales_num_processed"], 120000)
            self.assertEqual(sample_df.iloc[1]["sales_num_processed"], 120000)
            self.assertEqual(sample_df.iloc[0]["has_zhangqiu"], 1)
            self.assertEqual(sample_df.iloc[0]["has_dacong"], 1)
            self.assertEqual(sample_df.iloc[0]["contains_exact_phrase"], 1)
            self.assertEqual(sample_df.iloc[0]["is_relevant_title"], 1)
            self.assertEqual(sample_df.iloc[0]["sales_gt_10"], 1)
            self.assertEqual(sample_df.iloc[0]["is_seed"], 0)
            self.assertEqual(sample_df.iloc[0]["is_other_scallion_type"], 0)


if __name__ == "__main__":
    unittest.main()
