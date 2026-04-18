# 山东农业品牌数据项目

这是一个围绕山东农业品牌的开放数据与研究管线项目。项目以“品牌”为最小组织单元，持续整理不同电商平台和内容平台上的商品列表、商品详情、评论文本、销量表现与品牌感知信息，目标是形成一套可复核、可扩展、可用于后续分析的品牌级数据资产。

当前项目仍在迭代中，重点推进拼多多与淘宝平台的数据采集、清洗、详情页验证和评论目标构建。仓库中的脚本、数据目录和文档都围绕“从原始页面证据到结构化研究样本”的流程组织。

## 研究主线

项目目前分为两条主要研究线：

- **品牌感知与满意度**：关注消费者在评论、社交媒体和电商文本中如何描述品牌、产地、品质、服务、价格和购买体验。
- **销售表现与商品呈现**：关注电商平台上的商品标题、价格、销量、规格、店铺、产地证据、详情页信息和评论分布。

这两条线共享同一套品牌主数据和平台数据管线。前者更偏文本分析，后者更偏商品与交易场景分析。

## 数据管线总览

项目中的大多数数据会沿着下面的路径流动：

```text
品牌主数据
  -> 标准化品牌目录
  -> 平台原始采集
  -> 列表清洗
  -> 分析样本 / 复核样本
  -> 详情页与评论采集目标
  -> 商品详情 / 评论证据
  -> 字段抽取与汇总
  -> 研究输出
```

以拼多多为例，列表页先通过安卓设备或模拟器进行半自动采集，脚本保存每屏的 UI XML、文本节点和结构化 raw CSV。随后按品牌规则清洗列表，生成 `analysis_sample` 和 `review_sample`。这些样本再生成详情页验证目标，用于人工打开商品详情页后采集详情页字段、产地证据和评论文本。

## 仓库结构

```text
.
├── config/                         # 当前已初始化品牌的配置
├── data/
│   ├── master/                     # 跨品牌主数据与平台映射
│   └── brands/<brand_slug>/        # 单个品牌的数据管线与研究输出
├── docs/
│   ├── pipeline_flow/              # 平台流程、清洗规则和数据流说明
│   └── superpowers/                # 开发计划、实现记录和协作文档
├── outputs/                        # 跨品牌或跨平台的汇总输出
├── scripts/
│   ├── pinduoduo/                  # 拼多多采集、清洗、目标构建与汇总脚本
│   ├── taobao/                     # 淘宝列表清洗与评论目标构建脚本
│   ├── douyin/                     # 抖音相关脚本预留目录
│   ├── xiaohongshu/                # 小红书相关脚本预留目录
│   └── common/                     # 跨平台通用脚本预留目录
└── tests/                          # pytest 测试
```

单个品牌的数据通常放在：

```text
data/brands/<brand_slug>/pipelines/<platform>/
```

其中 `<brand_slug>` 是标准化品牌标识，例如 `zhangqiu_dacong`、`tengzhou_malingshu`；`<platform>` 是平台标识，例如 `pinduoduo` 或 `taobao`。

## 主数据

核心主数据位于 `data/master/`：

- `brands_master.csv`：山东农业品牌源主表。
- `brand_catalog.csv`：由主表派生的标准化品牌目录，包含品牌 slug、中文名、城市、品类、关键词、排除词和状态。
- `platform_mapping.csv`：跨平台字段或标识映射。
- `product_id_registry.csv`：商品级标识登记表。

当前仓库按品牌 slug 组织数据，因此新增品牌时应先确认 `brand_catalog.csv` 中已经存在稳定的 `brand_slug`。

## 当前推进中的品牌

当前已经进入拼多多列表采集、清洗或详情页验证阶段的品牌包括：

- `zhangqiu_dacong`：章丘大葱
- `laiwu_heizhu`：莱芜黑猪
- `huangdao_lanmei`：黄岛蓝莓
- `boshan_mihoutao`：博山猕猴桃
- `yicheng_shiliu`：峄城石榴
- `tengzhou_malingshu`：滕州马铃薯

不同品牌的进度并不完全一致。有的已经完成列表清洗，有的已经进入详情页验证，有的仍处于 raw 数据采集和规则迭代阶段。

## 拼多多流程入口

拼多多流程目前采用“人工操作页面 + 脚本保存证据”的半自动方式，避免完全自动化带来的风控和误采风险。详细说明见：

```text
docs/pipeline_flow/pinduoduo_pipeline.md
docs/pipeline_flow/brand_listing_cleaning_rules.md
```

常用命令如下。

采集搜索结果列表页：

```powershell
uv run python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

按品牌清洗列表页数据：

```powershell
uv run python scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py
uv run python scripts/pinduoduo/02_clean_laiwu_heizhu_listings.py
uv run python scripts/pinduoduo/02_clean_huangdao_lanmei_listings.py
uv run python scripts/pinduoduo/02_clean_boshan_mihoutao_listings.py
uv run python scripts/pinduoduo/02_clean_yicheng_shiliu_listings.py
uv run python scripts/pinduoduo/02_clean_tengzhou_malingshu_listings.py
```

从清洗样本生成详情页验证目标：

```powershell
uv run python scripts/pinduoduo/04_build_detail_targets.py --brand-slug tengzhou_malingshu
```

人工打开商品详情页后采集当前详情页证据：

```powershell
uv run python scripts/pinduoduo/05_capture_detail_manual.py `
  --brand-slug tengzhou_malingshu `
  --target-id tengzhou_malingshu_pdd_review_000001 `
  --device 127.0.0.1:16384
```

人工进入评论页后采集当前可见评论：

```powershell
uv run python scripts/pinduoduo/06_capture_comments_manual.py `
  --brand-slug tengzhou_malingshu `
  --target-id tengzhou_malingshu_pdd_review_000001 `
  --device 127.0.0.1:16384
```

汇总同一商品详情页 session 的多屏证据：

```powershell
uv run python scripts/pinduoduo/07_summarize_detail_sessions.py --brand-slug tengzhou_malingshu
```

拼多多数据阶段大致对应：

```text
listings/01_raw/       # 列表页原始采集
listings/02_clean/     # 列表页清洗结果
listings/03_targets/   # 详情页或评论采集目标
details/01_raw/        # 详情页原始证据
details/02_extract/    # 详情页字段汇总
comments/01_raw/       # 评论页原始证据
```

## 淘宝流程入口

淘宝流程目前主要围绕商品列表清洗、销量研究和评论目标构建。详细说明见：

```text
docs/pipeline_flow/taobao_pipeline.md
```

常用脚本包括：

```powershell
uv run python scripts/taobao/02_clean_listings.py
uv run python scripts/taobao/02_clean_zhangqiu_dacong_listings.py
uv run python scripts/taobao/03_build_comment_targets.py
```

淘宝数据通常位于：

```text
data/brands/<brand_slug>/pipelines/taobao/
```

## 数据与版本管理约定

本仓库优先保存可复核的结构化数据和轻量证据文件：

- 可以进入 Git：CSV、JSON、XML、文本节点、清洗结果、目标表、汇总表、脚本、测试和文档。
- 默认不进入 Git：截图 `screen.png`、本地虚拟环境、第三方参考仓库、缓存目录和临时输出。
- 截图证据保留在本地目录中，必要时可通过 Git LFS、release 附件或外部存储单独归档。

相关忽略规则位于 `.gitignore`。当前已忽略拼多多列表页和详情页采集产生的 `screen.png`，以避免仓库体积快速膨胀。

## 环境与依赖

项目使用 Python 3.11 及以上版本，依赖定义在 `pyproject.toml`：

```text
pandas
rapidocr-onnxruntime
pytest
```

推荐使用 `uv` 运行脚本和测试：

```powershell
uv sync --group dev
uv run --group dev python -m pytest tests/pinduoduo -q
```

如果需要连接安卓设备或模拟器采集拼多多页面，需要额外准备：

- 已登录拼多多的安卓设备或安卓模拟器。
- 可用的 ADB。
- 明确的设备 ID，例如 `127.0.0.1:16384` 或真实手机的 ADB 设备号。

## 测试

拼多多脚本已有较完整的单元测试覆盖，包括列表解析、OCR 恢复、品牌清洗规则、详情目标生成、详情页采集、评论采集和 session 汇总：

```powershell
uv run --group dev python -m pytest tests/pinduoduo -q
```

新增脚本时建议同步补充测试，优先验证字段抽取、文件输出、异常分支和 CLI 参数。

## 相关文档

- `docs/pipeline_flow/pinduoduo_pipeline.md`：拼多多列表、详情页和评论采集流程。
- `docs/pipeline_flow/brand_listing_cleaning_rules.md`：各品牌拼多多列表清洗规则。
- `docs/pipeline_flow/taobao_pipeline.md`：淘宝流程说明。
- `docs/superpowers/plans/`：阶段性开发计划和实现记录。

## 项目状态

这是一个持续建设中的研究型数据工程项目。当前重点不是一次性完成所有品牌，而是逐步建立稳定的数据目录、采集证据链、清洗规则、详情页验证方法和测试体系。后续可以继续扩展到更多山东农业品牌、更多平台，以及更系统的评论和销量分析。
