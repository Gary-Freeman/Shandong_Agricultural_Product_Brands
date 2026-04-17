# 拼多多列表页清洗设计说明

## 1. 背景

拼多多第一版半自动列表采集已经可以从 MuMu 模拟器中按屏保存 UI XML、文本节点 CSV、session 级 raw CSV，并追加到品牌级 `pinduoduo_listings_raw.csv`。真实试采数据暴露出三个清洗问题：

- 深滚后会混入推荐流商品，例如大姜、萝卜、垃圾袋、花苗、蓝莓苗等。
- 无限滚动和相邻屏重叠会让同一商品标题多次出现。
- 当前 XML 无法稳定提供商品 ID，部分商品也会缺少价格文本。

因此第二阶段需要建立 `02_clean` 清洗层，把品牌级 raw 表转换为可分析的 clean 表，同时保留排除样本用于人工复核。

## 2. 设计目标

第一版清洗只解决列表页 raw 数据的基础可用性：

- 只保留标题强相关的“大葱”商品。
- 在无商品 ID 的前提下，用标题和价格构造可解释的近似去重键。
- 标记并排除明显不符合关键词口径的商品。
- 生成完整 clean 表、分析样本表和排除检查样本。
- 不修改 `01_raw` 证据链，不删除原始采集数据。

## 3. 范围与边界

### 3.1 本阶段范围

- 输入：`data/brands/<brand_slug>/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv`
- 输出目录：`data/brands/<brand_slug>/pipelines/pinduoduo/listings/02_clean/`
- 第一版品牌：`zhangqiu_dacong`
- 清洗对象：拼多多搜索结果列表页商品候选。

### 3.2 明确不做

- 不进入商品详情页补商品 ID。
- 不依赖 Charles 抓包补接口字段。
- 不使用图片 OCR 做主清洗依据。
- 不删除或改写 `01_raw` 下的 session 证据。
- 不把“山东”“章丘”“济南”之外的广义大葱商品纳入分析样本。

## 4. 输入字段

清洗脚本读取品牌级 raw CSV，至少使用以下字段：

- `brand_slug`
- `platform`
- `search_keyword`
- `session_id`
- `screen_index`
- `card_index`
- `raw_title`
- `raw_price_text`
- `raw_heat_text`
- `raw_service_text`
- `source_text`
- `title_bounds`
- `card_bounds`
- `screenshot_path`
- `xml_path`
- `ocr_path`
- `capture_time`
- `parser_version`
- `notes`

如果 raw CSV 缺少某个字段，清洗脚本应补为空字符串，保证输出列稳定。

## 5. 相关性规则

一条商品进入分析样本必须同时满足：

1. `raw_title` 包含 `大葱`。
2. `raw_title` 至少包含 `山东`、`章丘`、`济南` 中的一个。

判断结果写入字段：

- `has_dacong`
- `has_shandong`
- `has_zhangqiu`
- `has_jinan`
- `has_required_geo`
- `is_relevant_title`

其中：

```text
has_required_geo = has_shandong or has_zhangqiu or has_jinan
is_relevant_title = has_dacong and has_required_geo
```

第一版只把 `is_relevant_title = 1` 且去重后保留的行放入 `pinduoduo_analysis_sample.csv`。

## 6. 排除规则

第一版排除原因使用可解释的规则字段，不引入复杂算法。

排除原因按优先级生成：

1. `missing_required_product_keyword`：标题不包含 `大葱`。
2. `missing_required_geo_keyword`：标题包含 `大葱`，但不包含 `山东`、`章丘`、`济南` 任意一个。
3. `duplicate`：相关标题通过关键词规则，但在跨 session 去重中不是保留行。

可选诊断标签：

- `is_seed_or_growing_material`：标题包含 `种子`、`葱种`、`种苗`、`葱苗`、`苗` 等词。第一版只作为诊断标签，不单独排除；如果同时满足“大葱 + 地理词”，仍可进入分析样本，后续研究口径再决定是否剔除。

## 7. 去重规则

去重范围为品牌级跨 session 去重，即对整个品牌级 `pinduoduo_listings_raw.csv` 进行去重，而不是只在单个 session 内去重。

当前 raw 数据没有商品 ID，因此第一版使用近似去重键：

```text
dedupe_key = normalized_title + "||" + normalized_price
```

规则：

- `normalized_title`：清洗空白、统一全角/半角空格、去掉常见装饰符号，保留中文、数字、字母和价格相关语义以外的标题主体。
- `normalized_price`：从 `raw_price_text` 中提取第一个数字价格，例如 `券后 ¥ 5.9` 提取为 `5.9`。
- 价格缺失时使用 `missing_price` 作为价格部分，避免把缺价商品和有价商品混在一个 key 里。

同一 `dedupe_key` 中只保留一条用于分析。保留优先级：

1. `raw_price_text` 非空优先。
2. `raw_heat_text` 非空优先。
3. `raw_service_text` 非空优先。
4. `screen_index` 更靠前优先。
5. `capture_time` 更早优先。
6. `session_id` 字符串更早优先。
7. `card_index` 更靠前优先。

诊断字段：

- `normalized_title`
- `price_value`
- `normalized_price`
- `dedupe_key`
- `duplicate_count`
- `dedupe_rank`
- `is_duplicate_kept`

## 8. 输出文件

清洗脚本生成三个 CSV，编码使用 `utf-8-sig`，方便 Excel/WPS 打开。

```text
data/brands/<brand_slug>/pipelines/pinduoduo/listings/02_clean/
  pinduoduo_cleaned_full.csv
  pinduoduo_analysis_sample.csv
  pinduoduo_exclusion_sample.csv
```

### 8.1 `pinduoduo_cleaned_full.csv`

包含所有 raw 行，并追加清洗、相关性、去重和排除诊断字段。该文件用于审计清洗过程。

### 8.2 `pinduoduo_analysis_sample.csv`

只包含满足以下条件的行：

- `is_relevant_title = 1`
- `is_duplicate_kept = 1`

这是第一版后续分析主表。

### 8.3 `pinduoduo_exclusion_sample.csv`

用于人工检查排除规则，包含被排除或重复丢弃的样本。第一版输出全部排除行；如果后续数据过大，再改成按原因分层抽样。

## 9. 脚本接口

新增脚本：

```text
scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py
scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py
```

CLI 参数：

```powershell
python scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py `
  --brand-slug zhangqiu_dacong `
  --repo-root .
```

默认输入：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv
```

默认输出：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/listings/02_clean/
```

可选参数：

- `--input`：覆盖默认 raw CSV 路径。
- `--output-dir`：覆盖默认输出目录。

## 10. 测试策略

新增测试：

```text
tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py
tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py
```

测试覆盖：

- 标题必须包含 `大葱`。
- 标题必须包含 `山东`、`章丘`、`济南` 至少一个。
- 标题仅包含 `大葱` 但没有地理词时被排除。
- 无关标题被排除。
- 跨 session 的重复标题 + 价格被去重。
- 重复组优先保留价格、热度、服务更完整且更靠前的记录。
- 价格解析支持 `¥ 23`、`券后 ¥ 5.9`、`3.88` 和空价格。
- 输出三个 CSV 文件，且 `analysis_sample`、`exclusion_sample` 行数符合预期。
- CLI 可以从仓库根目录直接运行 `--help`。

## 11. 成功标准

- `uv run --group dev python -m pytest tests/pinduoduo -v` 通过。
- `pinduoduo_cleaned_full.csv` 包含所有 raw 行和清洗诊断字段。
- `pinduoduo_analysis_sample.csv` 只保留“大葱 + 山东/章丘/济南”的跨 session 去重商品。
- `pinduoduo_exclusion_sample.csv` 可用于复核被排除的无关商品和重复商品。
- `01_raw` 证据链保持不变。
