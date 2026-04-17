# 淘宝数据流程

淘宝流程被刻意拆分为前后依赖的多个阶段，这样后续步骤始终读取上一步的清洗结果，而不是直接重复使用原始导出数据。

## 阶段说明

- `listings/01_raw/`：原始搜索结果导出数据。
- `listings/02_clean/`：完成去重和标准化后的商品列表，包含统一的 `item_key` / 商品 ID 字段。
- `listings/03_targets/`：用于后续采集商品页或评论的目标表。
- `product_pages/01_raw/` 与 `product_pages/02_clean/`：下游商品页快照及其清洗结果。
- `comments/01_seed_from_listings/`：由清洗后的商品列表生成的评论采集种子表。
- `comments/02_raw/` 与 `comments/03_clean/`：采集得到的评论原始数据与清洗结果。

## 依赖规则

评论采集应当从“清洗后的商品列表输出”开始，而不是直接从原始商品列表导出文件开始。这样可以在不同品牌和平台之间保持商品 ID、商品链接和去重规则的一致性。

## 章丘大葱样本口径说明

当前 `章丘大葱` 的 `listings/02_clean/taobao_analysis_sample.csv` 采用宽口径：

- 纳入条件：`is_relevant_title == 1` 且 `sales_gt_10 == 1`
- 不再用 `is_seed` 或 `is_other_scallion_type` 排除记录
- `is_seed` 和 `is_other_scallion_type` 仍保留为标签字段，后续销售分析可以按“鲜葱本体 / 种子种苗 / 其它葱型”分组或二次过滤

这样做是为了在章丘大葱淘宝列表页数据有限的情况下保留更多可分析样本，同时不丢失噪音识别信息。
