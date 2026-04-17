# 莱芜黑猪拼多多列表清洗实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 为莱芜黑猪拼多多列表 raw 数据新增一套专用 `02_clean` 清洗脚本和样本输出。

**Architecture:** 沿用章丘大葱拼多多清洗结构，新增莱芜黑猪专用 helper 和 CLI，不复用章丘大葱关键词规则。列表页阶段先按标题关键词保守清洗，详情页阶段再继续收窄口径。

**Tech Stack:** Python, pandas, pytest, uv.

---

### Task 1: 莱芜黑猪清洗 helper

**Files:**
- Create: `scripts/pinduoduo/02_clean_laiwu_heizhu_listings_core.py`
- Create: `tests/pinduoduo/test_laiwu_heizhu_listing_cleaner.py`

- [ ] **Step 1: Write failing tests**

覆盖以下行为：
- `莱芜 + 黑猪` 保留。
- `莱芜 + 黑山猪` 保留。
- `山东 + 香肠` 暂时保留。
- `莱芜 + 方火烧` 因缺少猪肉相关产品词排除。
- `陕西/沂蒙/金锣黑猪` 这类没有 `莱芜/济南/山东` 地域锚点的记录排除。
- 同一 `normalized_title + normalized_price` 只保留一条，其余标记为 `duplicate`。
- 缺价格相关商品用 `missing_price`，不和有价格记录强行合并。

- [ ] **Step 2: Verify tests fail**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_laiwu_heizhu_listing_cleaner.py -q
```

Expected: fail because `scripts.pinduoduo.02_clean_laiwu_heizhu_listings_core` does not exist.

- [ ] **Step 3: Implement helper**

新增字段：
- `has_laiwu`
- `has_shandong`
- `has_jinan`
- `has_required_geo`
- `has_heizhu`
- `has_heishanzhu`
- `has_sausage`
- `has_pork_product`
- `has_required_product`
- `is_relevant_title`
- `exclude_reason`

产品词规则：

```text
黑猪 / 黑山猪 / 香肠 / 猪肉 / 肉礼盒 / 五花肉 / 肋排 / 排骨 / 里脊 / 梅花肉 / 后腿肉 / 脊骨 / 猪排 / 猪腿肉
```

地域词规则：

```text
莱芜 / 济南 / 山东
```

排除原因：
- `missing_required_geo_keyword`
- `missing_required_product_keyword`
- `duplicate`

- [ ] **Step 4: Verify helper tests pass**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_laiwu_heizhu_listing_cleaner.py -q
```

Expected: pass.

### Task 2: 莱芜黑猪清洗 CLI

**Files:**
- Create: `scripts/pinduoduo/02_clean_laiwu_heizhu_listings.py`
- Create: `tests/pinduoduo/test_clean_laiwu_heizhu_listings_cli.py`

- [ ] **Step 1: Write failing CLI tests**

覆盖：
- `--help` 可直接运行。
- `--brand-slug` 只允许 `laiwu_heizhu`。
- 默认输入路径指向 `data/brands/laiwu_heizhu/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv`。
- 默认输出路径指向 `data/brands/laiwu_heizhu/pipelines/pinduoduo/listings/02_clean`。

- [ ] **Step 2: Verify CLI tests fail**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_clean_laiwu_heizhu_listings_cli.py -q
```

Expected: fail because `scripts/pinduoduo/02_clean_laiwu_heizhu_listings.py` does not exist.

- [ ] **Step 3: Implement CLI**

结构对齐 `scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py`，但导入 `scripts.pinduoduo.02_clean_laiwu_heizhu_listings_core`，并限制 `--brand-slug laiwu_heizhu`。

- [ ] **Step 4: Verify CLI tests pass**

Run:

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_clean_laiwu_heizhu_listings_cli.py -q
```

Expected: pass.

### Task 3: 生成真实清洗输出

**Files:**
- Create: `data/brands/laiwu_heizhu/pipelines/pinduoduo/listings/02_clean/pinduoduo_cleaned_full.csv`
- Create: `data/brands/laiwu_heizhu/pipelines/pinduoduo/listings/02_clean/pinduoduo_analysis_sample.csv`
- Create: `data/brands/laiwu_heizhu/pipelines/pinduoduo/listings/02_clean/pinduoduo_exclusion_sample.csv`

- [ ] **Step 1: Run full tests**

```powershell
uv run --group dev python -m pytest tests -v
```

- [ ] **Step 2: Run cleaner on real raw data**

```powershell
uv run --group dev python scripts/pinduoduo/02_clean_laiwu_heizhu_listings.py --brand-slug laiwu_heizhu --repo-root .
```

- [ ] **Step 3: Inspect counts**

检查 full、analysis、exclusion 行数和 `exclude_reason` 分布，确认没有明显反向排除。

- [ ] **Step 4: Commit**

只提交莱芜黑猪清洗脚本、测试、计划和本次 `02_clean` 输出，不提交其它未跟踪品牌或淘宝文件。
