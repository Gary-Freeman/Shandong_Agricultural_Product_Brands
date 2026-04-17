# 章丘大葱清洗脚本拆分实施计划

> **给执行代理看的说明：** 按任务逐项执行。需要使用 `superpowers:subagent-driven-development` 或 `superpowers:executing-plans`，并用复选框记录进度。

**目标：** 将旧版章丘淘宝清洗脚本整理成正式的品牌专用脚本，同时抽出一个以后可复用的淘宝列表清洗核心模块。

**架构：** 把 CSV 读取、文本清理、销量解析、去重、关键词标签等通用逻辑放入 `scripts/taobao/_listing_cleaner.py`。章丘大葱专用入口只负责指定当前仓库路径、配置章丘关键词规则，并保持和旧版输出口径兼容。

**技术栈：** Python 3、pandas、unittest。

---

**当前章丘样本口径：** `taobao_analysis_sample.csv` 使用旧版宽口径：保留 `is_relevant_title == 1` 且 `sales_gt_10 == 1` 的行。`is_seed == 1` 或 `is_other_scallion_type == 1` 的记录暂时仍保留在样本中，后续通过分组、解释或二级筛选处理，而不是在列表清洗阶段直接删除。

## 任务 1：抽出淘宝列表清洗通用核心

**涉及文件：**

- 新建：`scripts/taobao/_listing_cleaner.py`
- 新建：`tests/taobao/test_listing_cleaner.py`

- [x] 编写失败测试，覆盖销量解析、去重、关键词标签过滤等复用逻辑。
- [x] 运行 `python -m unittest tests.taobao.test_listing_cleaner -v`，确认因为模块缺失而失败。
- [x] 实现最小可用的通用清洗核心，并在注释中说明未来品牌需要改哪些配置。
- [x] 重新运行 `python -m unittest tests.taobao.test_listing_cleaner -v`，确认测试通过。

## 任务 2：新增章丘大葱正式入口脚本

**涉及文件：**

- 新建：`scripts/taobao/02_clean_zhangqiu_dacong_listings.py`
- 修改：`archive/legacy_scripts/zhangqiu_clean_csv_legacy.py`

- [x] 为章丘配置或 CLI 包装层添加失败测试。
- [x] 实现章丘专用薄入口：读取 `data/brands/zhangqiu_dacong/pipelines/taobao/listings/01_raw/taobao_listings_raw.csv`，写入 `listings/02_clean/`。
- [x] 在归档旧脚本中标记其已被新的正式脚本替代。
- [x] 重新运行目标测试，并抽查输出路径。

## 任务 3：输出结果冒烟检查

**涉及文件：**

- 仅验证，不新增代码。

- [x] 使用当前 raw CSV 运行一次章丘淘宝清洗脚本。
- [x] 确认 `taobao_cleaned_full.csv` 和 `taobao_analysis_sample.csv` 写入 `data/brands/zhangqiu_dacong/pipelines/taobao/listings/02_clean/`。
- [x] 确认分析样本在当前口径下保留真实章丘鲜葱商品，并通过标签标明种子、其他葱类等后续解释项。
