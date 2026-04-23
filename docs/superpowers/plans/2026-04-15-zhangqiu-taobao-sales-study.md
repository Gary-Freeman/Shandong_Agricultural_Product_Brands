# 章丘大葱淘宝销售研究实施计划

> **给执行代理看的说明：** 按任务逐项执行。需要使用 `superpowers:subagent-driven-development` 或 `superpowers:executing-plans`，并用复选框记录进度。

**目标：** 基于已有的 `章丘大葱` 淘宝清洗列表数据，构建一个可信的单品牌销售分析研究，不新增爬取，只产出重建后的分析样本、销售事实表和品牌级汇总结果。

**架构：** 保持现有淘宝管线输出不变，从 `data/brands/zhangqiu_dacong/pipelines/taobao/listings/02_clean/taobao_cleaned_full.csv` 读取数据。新增一个可导入的分析模块和一个运行脚本，将刷新后的分析输入和结果表写入 `studies/02_sales_performance/`。

**技术栈：** Python 3、pandas、unittest。

---

**口径更新：** 当前章丘大葱列表样本沿用旧版宽口径：保留 `is_relevant_title == 1` 且 `sales_gt_10 == 1` 的行，同时保留 `is_seed` 和 `is_other_scallion_type` 作为标签。计划中较早出现的“排除种子或其他葱类”的描述，以本段为准。

**仓库说明：** 早期编写本计划时，工作目录可能还不是 Git 仓库。现在如能正常执行 `git rev-parse --show-toplevel`，就按常规提交；否则只在计划文档中记录检查点。

## 任务 1：重建可信的章丘分析样本

**涉及文件：**

- 新建：`scripts/taobao/_single_brand_sales_study.py`
- 新建：`tests/__init__.py`
- 新建：`tests/taobao/__init__.py`
- 新建：`tests/taobao/test_single_brand_sales_study.py`

- [ ] 编写失败测试，验证 `rebuild_analysis_sample` 能按标题关键词、最低销量和噪声标签重建样本。
- [ ] 运行：

```powershell
python -m unittest tests.taobao.test_single_brand_sales_study -v
```

预期：因 `scripts.taobao._single_brand_sales_study` 尚不存在而失败。

- [ ] 实现 `scripts/taobao/_single_brand_sales_study.py` 的基础函数：

```python
read_csv_auto(path)
write_csv(df, path)
clean_text(value)
normalize_item_id(item_id, item_url)
rebuild_analysis_sample(cleaned_df, *, keyword_a, keyword_b, exact_phrase, min_sales)
```

实现要求：

- 自动尝试 `utf-8-sig`、`utf-8`、`gb18030`、`gbk`。
- 从 `商品id` 或商品链接中的 `id=` 规范化 `product_id`。
- 生成 `has_zhangqiu`、`has_dacong`、`contains_exact_phrase`、`is_relevant_title`、`sales_gt_10`。
- 按当前口径保留 `is_relevant_title == 1` 且 `sales_gt_10 == 1` 的记录，并保留种子、其他葱类标签供后续解释。

- [ ] 重新运行单测，确认通过。
- [ ] 如 Git 可用，提交：

```powershell
git add scripts/taobao/_single_brand_sales_study.py tests/__init__.py tests/taobao/__init__.py tests/taobao/test_single_brand_sales_study.py
git commit -m "feat: add zhangqiu taobao analysis sample rebuild"
```

## 任务 2：构建单品牌销售事实表和汇总表

**涉及文件：**

- 修改：`scripts/taobao/_single_brand_sales_study.py`
- 修改：`tests/taobao/test_single_brand_sales_study.py`

- [ ] 扩展测试，覆盖 `build_sales_facts` 和 `build_result_tables`。
- [ ] 运行单测，预期因为函数不存在而失败。
- [ ] 实现以下辅助函数：

```python
guess_store_type(item_url)
label_price_band(price)
build_sales_facts(analysis_sample, brand_row)
build_result_tables(facts)
```

事实表字段要求：

- 品牌字段：`brand_id`、`brand_slug`、`brand_name_zh`、`city`、`category`、`category_lv1`、`category_lv2`
- 商品字段：`product_id`、`product_url`、`product_title`
- 店铺字段：`shop_name`、`shop_location`、`store_type`、`is_tmall`
- 销售字段：`price`、`sales_volume_est`、`gmv_proxy`、`price_band`
- 时间字段：`capture_date`

汇总表要求：

- `top_products`
- `price_band_summary`
- `shop_summary`
- `location_summary`

- [ ] 重新运行单测，确认通过。
- [ ] 如 Git 可用，提交：

```powershell
git add scripts/taobao/_single_brand_sales_study.py tests/taobao/test_single_brand_sales_study.py
git commit -m "feat: add zhangqiu taobao sales facts and summaries"
```

## 任务 3：新增章丘销售研究运行脚本和 Markdown 摘要

**涉及文件：**

- 修改：`scripts/taobao/_single_brand_sales_study.py`
- 新建：`scripts/taobao/07_build_zhangqiu_sales_study.py`

- [ ] 添加集成式测试，验证 `run_zhangqiu_study` 会写出所有预期文件。
- [ ] 运行测试，预期因为 `run_zhangqiu_study` 尚不存在而失败。
- [ ] 实现：

```python
render_summary_markdown(facts, tables)
run_zhangqiu_study(*, clean_input, output_root)
```

摘要需包含：

- 商品数
- 店铺数
- 销量代理值总和
- GMV 代理值总和
- 当前头部商品

- [ ] 新建运行脚本 `scripts/taobao/07_build_zhangqiu_sales_study.py`，默认读取：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/listings/02_clean/taobao_cleaned_full.csv
```

默认输出：

```text
data/brands/zhangqiu_dacong/studies/02_sales_performance/
```

- [ ] 重新运行单测，确认全部通过。
- [ ] 如 Git 可用，提交：

```powershell
git add scripts/taobao/_single_brand_sales_study.py scripts/taobao/07_build_zhangqiu_sales_study.py tests/taobao/test_single_brand_sales_study.py
git commit -m "feat: add zhangqiu taobao sales study runner"
```

## 任务 4：在现有数据上运行章丘销售研究

**涉及文件：**

- 修改：`docs/superpowers/plans/2026-04-15-zhangqiu-taobao-sales-study.md`
- 更新：`data/brands/zhangqiu_dacong/studies/02_sales_performance/`

- [ ] 运行单品牌测试：

```powershell
python -m unittest tests.taobao.test_single_brand_sales_study -v
```

预期：全部通过。

- [ ] 构建章丘销售研究输出：

```powershell
python scripts/taobao/07_build_zhangqiu_sales_study.py
```

预期生成或刷新：

```text
data/brands/zhangqiu_dacong/studies/02_sales_performance/input_views/taobao_analysis_sample_rebuilt.csv
data/brands/zhangqiu_dacong/studies/02_sales_performance/input_views/taobao_sales_facts.csv
data/brands/zhangqiu_dacong/studies/02_sales_performance/results/top_products.csv
data/brands/zhangqiu_dacong/studies/02_sales_performance/results/price_band_summary.csv
data/brands/zhangqiu_dacong/studies/02_sales_performance/results/shop_summary.csv
data/brands/zhangqiu_dacong/studies/02_sales_performance/results/location_summary.csv
data/brands/zhangqiu_dacong/studies/02_sales_performance/results/summary.md
```

- [ ] 抽查输入和摘要：

```powershell
Get-Content data\brands\zhangqiu_dacong\studies\02_sales_performance\input_views\taobao_analysis_sample_rebuilt.csv -TotalCount 5
Get-Content data\brands\zhangqiu_dacong\studies\02_sales_performance\results\summary.md -TotalCount 20
```

预期：重建样本有数据行，`summary.md` 包含商品数、店铺数、销量代理值、GMV 代理值和头部商品。

- [ ] 在本文档追加验证记录：

```markdown
## 验证记录

- 2026-04-15：`python -m unittest tests.taobao.test_single_brand_sales_study -v` 通过。
- 2026-04-15：`python scripts/taobao/07_build_zhangqiu_sales_study.py` 已刷新章丘研究输出。
- 2026-04-15：抽查 `taobao_analysis_sample_rebuilt.csv` 和 `results/summary.md`，结果与清洗输入一致。
```

- [ ] 如 Git 可用，提交：

```powershell
git add docs/superpowers/plans/2026-04-15-zhangqiu-taobao-sales-study.md data/brands/zhangqiu_dacong/studies/02_sales_performance
git commit -m "chore: verify zhangqiu taobao sales study"
```
