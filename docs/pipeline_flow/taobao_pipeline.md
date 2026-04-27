# 淘宝评价研究流程

淘宝流程当前不再以“销量研究”作为主线，而是围绕人工截图证据、OCR 抽取和后续评价研究材料整理展开。目标是把商品详情页与评论页中的可见证据整理成老师可以直接使用的评论主表、详情证据表和主题整理结果。

## 阶段说明

- `listings/01_raw/`：原始搜索结果导出数据。
- `listings/02_clean/`：完成去重和标准化后的商品列表，主要服务样本入口和采集准备。
- `listings/03_targets/`：用于后续人工截图或评论采集的目标表。
- `manual_screenshots/01_raw/`：人工截图原始证据。
- `manual_screenshots/02_ocr/detail_top/`：详情页主信息 OCR 输出。
- `manual_screenshots/02_ocr/comments/`：评论 OCR 输出。
- `research/comment_master/`：评论主表。
- `research/detail_evidence/`：详情证据表。
- `research/theme_summary/`：评价主题和关键词整理结果。
- `research/delivery/`：面向老师的轻量交付表。

## 依赖规则

淘宝评价研究仍然从“清洗后的商品列表输出”开始，但 `listings/02_clean/` 不再被视为最终研究产物。它的职责是：

- 为人工截图和评论采集提供候选样本
- 统一商品 ID、标题和链接口径
- 为后续评论解释补充商品语境

真正的研究主产物是 `manual_screenshots/02_ocr/` 之后的评论表、详情证据表和主题整理结果。

## 当前重点流程

### 1. 生成样本入口

```bash
uv run python scripts/taobao/02_clean_listings.py
uv run python scripts/taobao/02_clean_zhangqiu_dacong_listings.py
uv run python scripts/taobao/03_build_comment_targets.py
```

这一阶段的核心是找到可研究样本，不是直接得出销售结论。

### 2. 采集人工截图证据

淘宝当前重点依赖人工截图 session。典型目录如下：

```text
data/brands/<brand_slug>/pipelines/taobao/manual_screenshots/01_raw/sessions/<session_id>/
```

其中会保存截图 manifest、原始截图文件和批次 metadata，用于后续 OCR 与复核。

### 3. 抽取详情页与评论 OCR

详情页顶部主信息 OCR：

```bash
uv run python scripts/taobao/05_extract_taobao_mobile_detail_ocr.py
```

评论 OCR：

```bash
uv run python scripts/taobao/06_extract_taobao_mobile_comment_ocr.py
```

当前重点输出位于：

```text
manual_screenshots/02_ocr/detail_top/
manual_screenshots/02_ocr/comments/
```

这一层是评价研究的证据留存层，必须保留截图回链、OCR 原文和字段级证据。

### 4. 整理研究材料层

下一步应从现有 OCR 结果整理出：

- `research/comment_master/taobao_comment_master.csv`
- `research/detail_evidence/taobao_detail_evidence.csv`
- `research/theme_summary/taobao_comment_theme_summary.csv`
- `research/delivery/brand_comment_summary.csv`

其中：

- 评论主表是老师最直接使用的核心表
- 详情证据表用于解释评论发生的商品语境
- 主题整理表用于快速查看消费者主要在评价什么

## 章丘大葱样板品牌说明

当前淘宝样板品牌优先使用 `章丘大葱`。原因是这个品牌已经具备：

- 人工截图批次
- 详情页 OCR 输出
- 评论 OCR 输出

因此它适合作为第一批“研究材料层”和“老师交付层”的验证样本。

## 当前非目标

以下内容不再作为淘宝主流程目标：

- 以销量代理指标为中心的品牌比较
- 把 `taobao_analysis_sample.csv` 当作最终研究交付
- 为淘宝继续扩展到抖音、小红书等其它平台接口

销量、价格和历史筛样字段仍可保留，但只作为背景变量或过渡资产。
