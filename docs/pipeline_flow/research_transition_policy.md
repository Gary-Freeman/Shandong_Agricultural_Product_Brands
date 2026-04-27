# 研究重构过渡规则

本文件用于约束“评价研究导向重构”期间的过渡处理方式，避免旧销售研究资产和新研究主线继续混杂。

## archive

以下内容应进入 `archive`：

- 不再被当前流程读取的旧文档
- 仅保留历史留档的一次性分析结果
- 已被新表替代的历史输出

判断标准：

- 不再参与当前流程
- 不再被新增工作依赖
- 主要用途是备查

## legacy

以下内容应标记为 `legacy`：

- 当前流程仍依赖的旧脚本
- 命名已经偏离当前主线的旧字段和旧表
- 仍承担过渡职责、但不再适合继续扩展的兼容资产

判断标准：

- 删除后会打断现有链路
- 当前实现阶段仍需要过渡复用
- 后续应拆分、重命名或替换

## 第一批 legacy 资产

- `scripts/taobao/_single_brand_sales_study.py`
- `taobao_analysis_sample.csv` 相关旧命名
- `sales_gt_10` 等历史筛样字段

## 第一批 archive 候选

- 旧“销售研究”说明文档
- 已经被研究材料层替代的一次性分析结果
- 不再作为老师交付入口的历史汇总表

## 当前交付出口

第一批老师交付文件应优先落在：

- `data/brands/<brand_slug>/pipelines/<platform>/research/delivery/`
- `outputs/research_delivery/`

其中前者保留品牌内交付材料，后者提供跨品牌或老师直接读取的轻量出口。

## 第二样板品牌约束

第二样板品牌优先从拼多多现有候选品牌中选择，判断标准是：

- 已完成 `details/01_raw/` 基础证据采集
- 已完成 `comments/01_raw/` 基础证据采集
- 能够回链到样本入口和详情页 session
- 当前证据完整度高于其它候选品牌

当前阶段不再通过扩展新平台来寻找第二样板品牌。

## 执行约束

- 新增脚本、文档和输出命名必须优先使用 `comment`、`review`、`evidence`、`theme`、`research`、`delivery`
- 不再新增以 `sales_study` 或 `sales_analysis` 为中心的主线资产
- 旧资产若短期仍被使用，先标 `legacy`，不立即硬删
