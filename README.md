# 山东农业品牌评价研究项目

这是一个围绕山东特色农产品品牌的研究支撑项目。项目以“品牌”为最小组织单元，持续整理淘宝与拼多多平台上的商品详情页、评论页和可见页面证据，目标是形成一套可复核、可扩展、可直接供老师使用的品牌级评价研究材料。

当前项目重点不是销售数据分析，而是把平台页面中的评论文本、详情表达、店铺表达和相关证据整理成结构化研究主表、主题整理结果和轻量交付表。

## 研究主线

项目当前只有一条主线：围绕淘宝与拼多多平台上的商品详情页、评论页和可见评价证据，整理山东特色农产品品牌的评价研究材料。

其中：

- 评论/评价文本是核心研究材料
- 详情页与店铺表达是辅助证据
- 商品列表清洗结果主要服务样本入口和采集准备
- 销量相关字段只作为背景变量保留，不再作为项目主产物

## 数据管线总览

项目中的主要数据会沿着下面的路径流动：

```text
品牌主数据
  -> 标准化品牌目录
  -> 平台原始采集
  -> 列表清洗
  -> 详情页与评论采集目标
  -> 商品详情 / 评论证据
  -> OCR 或字段抽取
  -> 研究主表
  -> 主题整理与交付输出
```

以淘宝为例，当前重点已经推进到人工截图证据、详情页 OCR 和评论 OCR。以拼多多为例，当前重点是保留详情页与评论页的可回查原始证据，后续再整理为研究材料层。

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
├── outputs/                        # 面向老师或跨品牌的轻量交付输出
├── scripts/
│   ├── pinduoduo/                  # 拼多多采集、清洗、证据整理脚本
│   ├── taobao/                     # 淘宝清洗、截图、OCR 与研究材料整理脚本
│   └── common/                     # 跨平台通用脚本预留目录
└── tests/                          # pytest 测试
```

单个品牌的数据通常放在：

```text
data/brands/<brand_slug>/pipelines/<platform>/
```

其中 `<brand_slug>` 是标准化品牌标识，例如 `zhangqiu_dacong`、`tengzhou_malingshu`；`<platform>` 当前只包括 `taobao` 与 `pinduoduo`。

## 主数据

核心主数据位于 `data/master/`：

- `brands_master.csv`：山东农业品牌源主表
- `brand_catalog.csv`：标准化品牌目录
- `platform_mapping.csv`：平台字段或标识映射
- `product_id_registry.csv`：商品级标识登记表

新增品牌或扩展样板品牌前，应先确认 `brand_catalog.csv` 中已经存在稳定的 `brand_slug`。

## 当前推进中的品牌

当前已经进入拼多多或淘宝采集、清洗、详情页验证或评论整理阶段的品牌包括：

- `zhangqiu_dacong`：章丘大葱
- `laiwu_heizhu`：莱芜黑猪
- `huangdao_lanmei`：黄岛蓝莓
- `boshan_mihoutao`：博山猕猴桃
- `yicheng_shiliu`：峄城石榴
- `tengzhou_malingshu`：滕州马铃薯

项目总目标会扩展到 `8` 个品牌，但当前实现策略是先做 `1` 到 `2` 个深度样板品牌。

## 淘宝流程入口

淘宝流程当前重点围绕人工截图证据、详情页 OCR、评论 OCR 和后续研究材料整理展开。详细说明见：

```text
docs/pipeline_flow/taobao_pipeline.md
```

当前数据阶段以评价研究为主：

```text
manual_screenshots/01_raw/         # 人工截图原始证据
manual_screenshots/02_ocr/detail_top/
manual_screenshots/02_ocr/comments/
research/comment_master/
research/detail_evidence/
research/theme_summary/
research/delivery/
```

## 拼多多流程入口

拼多多流程当前采用“人工操作页面 + 脚本保存证据”的半自动方式，重点保留详情页与评论页的可复核证据，并作为淘宝之外的第二平台对照来源。详细说明见：

```text
docs/pipeline_flow/pinduoduo_pipeline.md
docs/pipeline_flow/brand_listing_cleaning_rules.md
```

拼多多数据阶段大致对应：

```text
listings/01_raw/       # 列表页原始采集
listings/02_clean/     # 列表页清洗结果
listings/03_targets/   # 详情页或评论采集目标
details/01_raw/        # 详情页原始证据
details/02_extract/    # 详情页字段汇总
comments/01_raw/       # 评论页原始证据
research/              # 后续研究材料层
```

## 当前交付入口

章丘大葱淘宝样板品牌的当前研究交付位于：

- `data/brands/zhangqiu_dacong/pipelines/taobao/research/comment_master/`
- `data/brands/zhangqiu_dacong/pipelines/taobao/research/theme_summary/`
- `data/brands/zhangqiu_dacong/pipelines/taobao/research/delivery/`
- `outputs/research_delivery/`

后续第二样板品牌优先从拼多多现有证据最完整的品牌中选择，而不是继续扩展新平台。

## 数据与版本管理约定

本仓库优先保存可复核的结构化数据和轻量证据文件：

- 可以进入 Git：CSV、JSON、XML、文本节点、OCR 输出、清洗结果、目标表、汇总表、脚本、测试和文档
- 默认不进入 Git：截图 `screen.png`、本地虚拟环境、缓存目录和临时输出
- 截图证据可保留在本地目录，必要时单独归档

与当前主线不再一致但短期仍被流程依赖的资产，应标记为 `legacy`。已经退出当前流程、仅需备查的旧资产，应迁入 `archive`。

## 环境与依赖

项目使用 Python 3.11 及以上版本，依赖定义在 `pyproject.toml`：

```text
pandas
rapidocr-onnxruntime
pytest
```

推荐使用 `uv` 运行脚本和测试：

```bash
uv sync --group dev
uv run --group dev python -m pytest tests/taobao -q
uv run --group dev python -m pytest tests/pinduoduo -q
```

如果需要连接安卓设备或模拟器采集拼多多页面，需要额外准备：

- 已登录拼多多的安卓设备或安卓模拟器
- 可用的 ADB
- 明确的设备 ID，例如 `127.0.0.1:16384`

## 测试

当前测试主要覆盖：

- 淘宝截图 session、详情页 OCR 和评论 OCR
- 拼多多列表解析、品牌清洗、详情页采集、评论页采集和 session 汇总

新增脚本时应同步补充测试，优先验证：

- 字段抽取
- 文件输出
- 异常分支
- CLI 参数
- 研究材料表结构

## 相关文档

- `docs/pipeline_flow/taobao_pipeline.md`：淘宝评价研究流程
- `docs/pipeline_flow/pinduoduo_pipeline.md`：拼多多评价研究流程
- `docs/pipeline_flow/brand_listing_cleaning_rules.md`：各品牌拼多多列表清洗规则
- `docs/superpowers/specs/`：设计文档
- `docs/superpowers/plans/`：实施计划和执行记录

## 项目状态

这是一个持续建设中的研究型数据工程项目。当前最重要的工作不是一次性完成所有品牌，而是先建立稳定的证据链、研究主表、主题整理结果和老师可直接使用的交付表，再把这套方法逐步复制到更多品牌。
