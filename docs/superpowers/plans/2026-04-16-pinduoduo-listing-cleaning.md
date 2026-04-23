# 拼多多列表清洗实施计划

> **给执行代理看的说明：** 按任务逐项执行。需要使用 `superpowers:subagent-driven-development` 或 `superpowers:executing-plans`，并用复选框记录进度。

**目标：** 为章丘大葱拼多多数据构建 `01_raw -> 02_clean` 列表清洗流程。

**架构：** 保持 `01_raw` 原始采集数据不可变，新增一个聚焦的清洗核心模块和一个薄 CLI 入口。清洗模块读取品牌级 raw CSV，补充相关性、价格、去重和排除原因等诊断字段，写出 full / analysis / exclusion 三类 CSV；截图和 XML 证据文件不做改动。

**技术栈：** Python 3.11+、pandas、pytest、uv。

---

## 文件结构

新建：

- `scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py`：清洗函数和 `build_clean_outputs`。
- `scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py`：CLI 入口，提供默认 raw/clean 路径。
- `tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py`：相关性、价格解析、去重和输出文件的单元测试。
- `tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py`：CLI 直接执行、参数解析和输出路径测试。

实现清洗器时不要修改 `01_raw` 数据，也不要修改采集脚本。

## 任务 1：清洗核心模块

**涉及文件：**

- 新建：`scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py`
- 新建：`tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py`

- [ ] 编写失败测试，覆盖：
  - 拼多多价格文本解析，例如 `￥23`、`券后 ￥5.9`、纯数字。
  - 标题规范化：去空格、去装饰符号。
  - 地域词和产品词判断。
  - 跨 session 去重。
  - 种子/育苗标签。
  - full / analysis / exclusion 输出文件。

- [ ] 运行：

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py -v
```

预期：因为 `scripts.pinduoduo.02_clean_zhangqiu_dacong_listings_core` 不存在而失败。

- [ ] 实现 `02_clean_zhangqiu_dacong_listings_core.py`。

公开函数要求：

```python
read_csv_auto(path: str | Path) -> pd.DataFrame
write_csv_strict(df: pd.DataFrame, path: str | Path) -> Path
clean_text(value: object) -> str
normalize_title(value: object) -> str
parse_price(value: object) -> float | None
build_clean_outputs(source: str | Path | pd.DataFrame, output_dir: str | Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]
```

核心规则：

- `read_csv_auto` 依次尝试 `utf-8-sig`、`utf-8`、`gb18030`、`gbk`。
- `write_csv_strict` 写 `utf-8-sig`；如果文件被 Excel/WPS 占用，抛出清晰的 `PermissionError`。
- 缺失 raw 列补空字符串。
- `normalized_title` 去除空白和常见标题装饰符。
- `parse_price` 取价格文本中的第一个数字，解析失败返回 `None`。
- `price_value` 保存浮点数；`normalized_price` 保存紧凑字符串，例如 `5.9`、`23`、`missing_price`。
- `dedupe_key = normalized_title + "||" + normalized_price`。
- 重复组排序优先级：
  - `raw_price_text` 非空优先。
  - `raw_heat_text` 非空优先。
  - `raw_service_text` 非空优先。
  - `screen_index` 数字升序。
  - `capture_time` 升序。
  - `session_id` 升序。
  - `card_index` 数字升序。
- 输出 `duplicate_count`、`dedupe_rank`、`is_duplicate_kept`。
- `exclude_reason` 优先级：
  - `missing_required_product_keyword`
  - `missing_required_geo_keyword`
  - `duplicate`
  - 保留样本为空字符串。
- `analysis_df` 只包含 `is_relevant_title == 1` 且 `is_duplicate_kept == 1` 的行。
- `exclusion_df` 只包含 `exclude_reason != ""` 的行。

- [ ] 重新运行核心测试，确认通过。

- [ ] 提交：

```powershell
git add scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py tests/pinduoduo/test_zhangqiu_dacong_listing_cleaner.py
git commit -m "feat: add pinduoduo listing cleaner"
```

## 任务 2：CLI 入口

**涉及文件：**

- 新建：`scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py`
- 新建：`tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py`

- [ ] 编写失败 CLI 测试，覆盖：
  - 直接运行 `--help`。
  - 参数解析。
  - 默认输入路径。
  - 默认输出目录。
  - `run_cleaning` 调用核心清洗函数。

CLI 模块需暴露：

```python
parse_args(argv: list[str] | None = None) -> argparse.Namespace
default_input_path(repo_root: Path, brand_slug: str) -> Path
default_output_dir(repo_root: Path, brand_slug: str) -> Path
run_cleaning(args: argparse.Namespace) -> tuple[Path, Path, Path]
main() -> None
```

直接执行需可用：

```powershell
python scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py --help
```

- [ ] 运行：

```powershell
uv run --group dev python -m pytest tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py -v
```

预期：因为 CLI 文件不存在而失败。

- [ ] 实现 `02_clean_zhangqiu_dacong_listings.py`。

实现要求：

- 文件直接运行时，将仓库根目录加入 `sys.path`，与 `01_capture_listings_manual.py` 保持一致。
- `--brand-slug` 必填。
- `--repo-root` 默认仓库根目录。
- `--input` 可选，默认品牌级 raw CSV。
- `--output-dir` 可选，默认品牌 `listings/02_clean`。
- `run_cleaning` 调用 `build_clean_outputs(input_path, output_dir=output_dir)`。
- 打印简短中文摘要：full / analysis / exclusion 行数和输出目录。

- [ ] 重新运行 CLI 测试，确认通过。

- [ ] 提交：

```powershell
git add scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py tests/pinduoduo/test_clean_zhangqiu_dacong_listings_cli.py
git commit -m "feat: add pinduoduo listing cleaner CLI"
```

## 任务 3：真实数据验证

**涉及文件：**

- 如需要，修改：`docs/superpowers/plans/2026-04-16-pinduoduo-listing-cleaning.md`
- 运行 CLI 后生成：
  - `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_cleaned_full.csv`
  - `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_analysis_sample.csv`
  - `data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_exclusion_sample.csv`

- [ ] 查看当前 raw 数据：

```powershell
$raw = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv -Encoding utf8
"raw_rows=$($raw.Count)"
$raw | Group-Object session_id | Select-Object Name,Count
```

预期：raw 数据能被读取，并包含试采 session。

- [ ] 运行所有拼多多测试：

```powershell
uv run --group dev python -m pytest tests/pinduoduo -v
```

预期：全部通过。

- [ ] 对真实 raw 数据运行清洗：

```powershell
uv run --group dev python scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py --brand-slug zhangqiu_dacong --repo-root .
```

预期：生成三个 `02_clean` CSV。

- [ ] 检查输出行数和排除原因：

```powershell
$full = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_cleaned_full.csv -Encoding utf8
$analysis = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_analysis_sample.csv -Encoding utf8
$excluded = Import-Csv data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean/pinduoduo_exclusion_sample.csv -Encoding utf8
"full=$($full.Count)"
"analysis=$($analysis.Count)"
"excluded=$($excluded.Count)"
$excluded | Group-Object exclude_reason | Select-Object Name,Count
```

预期：`full` 等于 raw 行数；`analysis` 小于 full；排除原因包括缺少产品词、缺少地域词和重复项。

- [ ] 提交真实清洗输出：

```powershell
git add data/brands/zhangqiu_dacong/pipelines/pinduoduo/listings/02_clean
git commit -m "data: add pinduoduo cleaned listing outputs"
```

## 最终验证

全部任务完成后运行：

```powershell
uv run --group dev python -m pytest tests -v
```

预期：全部测试通过。
