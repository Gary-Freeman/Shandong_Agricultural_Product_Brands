# 拼多多评价研究流程

拼多多流程当前用于补充淘宝之外的评价研究证据，重点是通过半自动采集保留可复核的列表页、详情页和评论页原始材料。它的定位不是继续扩展平台范围，而是作为淘宝之外的第二个研究平台和后续样板品牌对照来源。

## 阶段说明

- `listings/01_raw/sessions/<session_id>/`：一次半自动采集证据包，包含每屏截图、UI XML、UI 文本节点 CSV 和 session 级 raw CSV。
- `listings/01_raw/pinduoduo_listings_raw.csv`：品牌级列表页 raw 汇总文件，供后续清洗读取。
- `listings/02_clean/`：清洗输出目录，主要服务样本入口和采集准备。
- `listings/03_targets/`：详情页或评论采集目标表。
- `details/01_raw/`：详情页原始证据。
- `details/02_extract/`：详情页字段或 session 汇总结果。
- `comments/01_raw/`：评论页原始证据。
- `research/`：后续研究材料层，承接评论主表、详情证据表和主题整理输出。

## 手动采集流程

### 1. 采集搜索结果列表页

```bash
uv run python scripts/pinduoduo/01_capture_listings_manual.py \
  --brand-slug zhangqiu_dacong \
  --search-keyword 章丘大葱 \
  --device 127.0.0.1:16384
```

目标是保留样本入口证据，而不是直接做销量结论。

### 2. 清洗列表并生成详情目标

```bash
uv run python scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py
uv run python scripts/pinduoduo/04_build_detail_targets.py --brand-slug tengzhou_malingshu
```

`analysis_sample` 和 `review_sample` 仍然保留，但它们的作用是：

- 帮助找到可研究样本
- 组织详情页和评论页采集顺序
- 为后续评论解释提供商品背景

### 3. 采集详情页与评论页证据

详情页采集：

```bash
uv run python scripts/pinduoduo/05_capture_detail_manual.py \
  --brand-slug tengzhou_malingshu \
  --target-id tengzhou_malingshu_pdd_review_000001 \
  --device 127.0.0.1:16384
```

评论页采集：

```bash
uv run python scripts/pinduoduo/06_capture_comments_manual.py \
  --brand-slug tengzhou_malingshu \
  --target-id tengzhou_malingshu_pdd_review_000001 \
  --device 127.0.0.1:16384
```

这些原始证据应至少保留：

- `screen.png`
- `window.xml`
- `ui_text_nodes.csv`
- raw session CSV
- metadata

### 4. 汇总详情页 session

```bash
uv run python scripts/pinduoduo/07_summarize_detail_sessions.py --brand-slug tengzhou_malingshu
```

该输出可作为详情证据层的一部分，但不应被误解为最终研究交付。

## 当前研究定位

拼多多在当前阶段承担两种角色：

1. 提供淘宝之外的补充证据来源
2. 作为第二样板品牌的候选平台，验证“证据 -> 研究材料 -> 交付”这套流程是否可复用

因此，当前更重要的是提升已有详情页和评论页证据的可用性，而不是继续扩到更多新平台。

## 第二样板品牌选择规则

后续若从拼多多中选择第二样板品牌，优先标准应是：

- 已完成 `details/01_raw/` 基础证据采集
- 已完成 `comments/01_raw/` 基础证据采集
- 能够稳定回链到样本入口和详情页 session
- 当前证据完整度高于其它候选品牌

## 当前非目标

以下内容不再作为拼多多主流程目标：

- 继续把拼多多流程解释为“销售分析扩展”
- 在当前阶段新增淘宝、拼多多之外的平台研究流程
- 把原始采集表直接当作老师最终交付

拼多多当前最重要的价值，是为评价研究提供第二平台证据，而不是继续扩平台。
