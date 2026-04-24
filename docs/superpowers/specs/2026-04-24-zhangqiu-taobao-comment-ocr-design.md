# 章丘淘宝评论 OCR 设计

## 目标

为 2026-04-23 这一批章丘大葱淘宝人工评论截图构建一条第一版 OCR 管线。该管线需要把每一条当前可见且有效的评论转换为一行结构化数据，同时保留 OCR 证据和被排除样本，以便后续复核。

这一 OCR 阶段只处理当前截图批次中可见的评论，不尝试为每个商品采集全部评论，也不修改现有的淘宝 listings 或 comment-target 管线。

## 范围

本设计包括：

- 从现有人工截图 session 中读取 `page_type == comment` 的截图。
- 对每张评论截图运行整图 OCR。
- 将 OCR blocks 归组为评论候选项。
- 为每条当前可见且有效的评论输出一行数据。
- 将明显无效或非评论内容输出到单独的复核表中。
- 将每条评论回链到配对的详情页截图，并复制对应的详情页标题和店铺名。

本设计不包括：

- 额外截图采集。
- 商品级全量评论抓取。
- 情感分析、主题编码或下游研究标签。
- 写入现有淘宝 `comments/` 管线表。

## 源数据

源 session：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/
```

截图 manifest 中已经存在成对记录，例如：

```text
01_detail_01.jpg
01_comment_01.jpg
```

详情页输出与评论页输出之间稳定的关联键为：

```text
source_session_id + sample_group
```

其中：

- `source_session_id` 为 `20260423_taobao_search_filtered_recapture`
- `sample_group` 为 `01` 到 `40`

## 输出位置

评论 OCR 输出放在一个新的同级目录中：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/
```

该管线会写出：

```text
ocr_text_by_screenshot.csv
taobao_comment_raw_ocr.csv
taobao_comment_exclusion_sample.csv
metadata.json
screens/<sample_group>/ocr.txt
```

这样可以将评论 OCR 输出与以下目录明确分开：

- `manual_screenshots/02_ocr/detail_top/`
- `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`
- `data/brands/zhangqiu_dacong/pipelines/taobao/comments/`

## 架构

这条评论 OCR 管线应复用详情页顶部 OCR 的总体模式：

1. 读取 manifest，仅保留 `page_type == comment`。
2. 对整张截图运行 RapidOCR。
3. 将 OCR 输出标准化为带坐标信息、可排序的文本 blocks。
4. 将全部 OCR blocks 持久化，作为审计证据。
5. 过滤明显的 UI 噪声和无效评论文本。
6. 依据纵向布局和元数据线索，将剩余 blocks 归组为评论候选项。
7. 将每个候选项解析为结构化字段。
8. 将有效评论写入主输出表，将被排除候选项写入 exclusion 输出表。
9. 通过 `source_session_id + sample_group` 关联详情页 OCR 输出，并回填配对详情页标题和店铺名。

这一 OCR 阶段必须优先保证可追溯性，而不是做激进归一化。每一行解析后的评论都应当能通过 `comment_source_text`、逐屏 OCR 文本文件以及 block 级 OCR 记录进行解释和回查。

## 文件结构

计划中的文件：

```text
scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
scripts/taobao/06_extract_comments_from_screenshots_ocr.py
tests/taobao/test_comment_ocr.py
tests/taobao/test_comment_ocr_cli.py
```

职责划分：

- `06_extract_comments_from_screenshots_ocr_core.py`
  - OCR block 标准化
  - comment manifest 过滤
  - 候选评论归组
  - 字段提取
  - 排除分类
  - CSV 和 metadata 写入

- `06_extract_comments_from_screenshots_ocr.py`
  - CLI 参数解析
  - OCR 引擎创建
  - session 读取
  - 批量执行

- `test_comment_ocr.py`
  - 使用手写 OCR blocks 的纯函数测试

- `test_comment_ocr_cli.py`
  - 使用 mock OCR 引擎的 CLI 测试

## 证据输出

### `ocr_text_by_screenshot.csv`

block 级证据表沿用详情页 OCR 使用的相同几何字段结构：

```text
source_session_id,sample_group,page_type,capture_index,block_index,text,confidence,bounds,left,top,right,bottom,center_x,center_y,screenshot_path
```

### `screens/<sample_group>/ocr.txt`

每张截图还应输出一份按从上到下顺序排列的纯文本 OCR dump，便于快速人工检查。

## 主输出表结构

### `taobao_comment_raw_ocr.csv`

每一行代表一条当前可见且有效的评论：

```text
brand_slug
brand_name
platform
source_session_id
sample_group
comment_screenshot_file
detail_screenshot_file
screenshot_path
ocr_path
comment_id
comment_index
detail_title_text
detail_shop_name
raw_rating_text
raw_comment_text
raw_user_text
raw_user_vip_text
raw_user_level_text
raw_purchase_quantity_text
raw_comment_time_text
raw_sku_text
raw_repurchase_text
raw_comment_tag_text
raw_image_marker_text
raw_followup_text
raw_followup_time_text
raw_like_count_text
raw_seller_reply_text
raw_extra_metadata_text
comment_source_text
has_88vip
has_image
has_followup
has_seller_reply
is_repurchase
like_count_value
parse_confidence
is_truncated
truncation_position
layout_warning
parser_version
notes
```

字段说明：

- `detail_title_text` 和 `detail_shop_name` 从配对详情页 OCR 输出复制而来。
- `detail_screenshot_file` 通常应为 `<sample_group>_detail_01.jpg`。
- `comment_id` 应该是确定性的，并且在这一批数据中唯一，例如基于 `brand_slug`、`sample_group` 和 `comment_index` 生成。
- `raw_user_level_text` 是显示在用户名右侧的用户等级或身份文字的 OCR 原文。
- `raw_purchase_quantity_text` 保存可见的购买数量文本。
- `raw_repurchase_text` 保存明确的回购相关表述。
- `raw_comment_tag_text` 保存平台可见的评论标签。
- `raw_extra_metadata_text` 保存无法高置信映射到其他字段的评论相关附加文本。
- `like_count_value` 只有在 OCR 文本可以无歧义解析为整数时才填写；否则留空，并仅保留 `raw_like_count_text`。

## 排除输出表

### `taobao_comment_exclusion_sample.csv`

每一行表示一个被排除的候选项或被排除的文本片段：

```text
brand_slug
brand_name
platform
source_session_id
sample_group
comment_screenshot_file
screenshot_path
candidate_index
excluded_text
exclude_reason
source_text
parser_version
notes
```

该表存在的目的，是为了让无效内容或被过滤内容仍然可以被审计和回看。

## 评论归组规则

归组阶段应当基于以下排序后的 OCR blocks 进行处理：

```text
top, left, block_index
```

归组逻辑应依赖以下组合信号：

- 纵向距离接近
- 已知的评论元数据标记
- 已知的回复或追评标记
- 短元数据 block 与长正文 block 的差异

候选评论归组的基本假设：

- 一个评论候选项可能包含用户名、VIP 文本、等级文本、评价等级、正文、时间、SKU、图片标记、回购表述、追评文本、点赞数和商家回复。
- 某些字段即使对于有效评论也可能缺失。
- 截图顶部和底部可见的评论可能被裁切。

归组逻辑应保持保守。如果两段相邻评论正文无法被可靠分开，则该候选项应保留为低置信，而不是被强行写成高置信结构化结果。

## 置信度与裁切标记

每一条输出行都应包含质量标记。

### `parse_confidence`

允许值：

```text
high
medium
low
```

规则：

- `high`：正文较完整，并且至少存在一个辅助元数据字段，例如用户、时间或 SKU。
- `medium`：正文看起来完整，但元数据支持较弱。
- `low`：看起来像评论，但结构缺失明显、OCR 损坏较重，或存在明显的局部截断。

### `is_truncated`

允许值：

```text
0
1
```

### `truncation_position`

允许值：

```text
none
top
bottom
```

对于顶部或底部被裁切的评论，只要仍然保留了有用的正文内容，就应保留在主输出表中，但必须标记为低置信且带有裁切标记。

## 布局警告

如果没有发现可疑情况，`layout_warning` 应为空。否则可以包含如下取值：

```text
possible_stitch_gap
large_vertical_gap
bottom_cutoff
top_cutoff
```

这个字段用于标记截图布局问题，例如长图拼接错误，或 block 之间出现异常断裂，导致评论归组可信度下降。

## 无效评论排除规则

第一版排除规则应当去掉明显不具研究价值的内容，同时保留边界情况供复核。

计划中的 `exclude_reason` 包括：

```text
default_positive_review
too_short_generic
navigation_or_filter_text
shop_or_product_noise
duplicate_stitch_fragment
truncated_without_body
no_comment_body
```

解释如下：

- `default_positive_review`：系统生成的默认好评，没有实质用户文本。
- `too_short_generic`：过短且信息量极低的泛化评论文本。
- `navigation_or_filter_text`：排序、筛选、页签、按钮和导航文本。
- `shop_or_product_noise`：商品标题残留、推荐文案或店铺 UI 噪声。
- `duplicate_stitch_fragment`：长图拼接重叠引入的重复片段。
- `truncated_without_body`：被裁切且没有可用评论正文的片段。
- `no_comment_body`：候选项中存在元数据，但没有可用评论正文。

需要强调的区分规则：

- 一条很短但有明确意义的评论，例如关于新鲜度或分量的简短评价，应保留在主表中。
- 一条部分裁切但仍有可用正文的评论，也应保留在主表中，但标记为低置信。

## 字段提取规则

第一版字段提取应优先保留 OCR 原文，而不是做激进标准化。

主要字段预期如下：

- `raw_rating_text`：如 `超赞`、`一般`、`糟糕`
- `raw_user_vip_text`：如 `88VIP`
- `raw_user_level_text`：显示在用户名右侧的用户状态或等级文本
- `raw_purchase_quantity_text`：描述购买件数的文本
- `raw_comment_time_text`：可见的评论时间戳
- `raw_sku_text`：购买的规格或变体文本
- `raw_repurchase_text`：明确的回购表述
- `raw_image_marker_text`：表示附图存在的可见文本
- `raw_followup_text`：可见的追评文本
- `raw_followup_time_text`：与追评相关的时间文本
- `raw_like_count_text`：可见的点赞数文本
- `raw_seller_reply_text`：商家回复文本

布尔和解析辅助字段：

- 当 `raw_user_vip_text` 明确表示 88VIP 时，`has_88vip = 1`，否则为 `0`
- 当候选项中可见附图标记时，`has_image = 1`，否则为 `0`
- 当存在追评文本时，`has_followup = 1`，否则为 `0`
- 当存在商家回复文本时，`has_seller_reply = 1`，否则为 `0`
- 当能高置信识别出回购表述时，`is_repurchase = 1`，否则为 `0`
- `like_count_value` 只有在可以可靠解析为整数时才填写

## 与详情页 OCR 的关联

评论 OCR 管线必须从以下配对详情页 OCR 输出中补充字段：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv
```

关联规则：

```text
source_session_id + sample_group
```

从详情页 OCR 复制的字段为：

```text
detail_title_text
detail_shop_name
detail_screenshot_file
```

评论表中不应复制详情页价格字段。

## CLI 行为

评论 OCR 的 CLI 应与详情页 OCR CLI 保持相似结构。

预期参数：

```text
--session-root
--output-dir
--min-confidence
--max-images
--overwrite
```

行为要求：

- 从提供的 session root 中读取源 metadata 和 screenshot manifest。
- 只保留评论截图。
- 默认输出目录应位于 `manual_screenshots/02_ocr/comments/` 下。
- 执行 OCR 时逐图打印进度。
- 通过 `--max-images` 支持小规模 probe 试跑。
- 当输出目录已存在且未提供 `--overwrite` 时，应拒绝写入。

## 测试策略

单元测试应避免运行真实 OCR。

核心测试应覆盖：

- OCR block 标准化
- comment manifest 过滤
- 单张截图中多条评论的归组
- 评价等级、用户名、88VIP、用户等级、购买数量、时间、SKU、回购文本、图片标记、追评、点赞数和商家回复的字段提取
- 默认好评和 UI 噪声的排除
- 裁切处理
- 布局警告处理
- 基于 `source_session_id + sample_group` 的详情页字段回填
- 主表、排除表、block 证据和 metadata 的输出写入

CLI 测试应覆盖：

- 默认输出目录计算
- 使用 mock OCR 的小批次评论截图执行
- `--max-images`
- 已存在输出目录时的拒绝逻辑

## 风险与第一版限制

已知风险：

- 长拼接截图可能导致评论重复或被切裂。
- OCR 损坏可能影响评价等级、VIP 标识和数字字段识别。
- 顶部和底部评论可能只部分可见。
- 用户名、SKU 和时间文本可能分布在多行中，且顺序不稳定。

第一版应优先做到：

- 保留证据
- 保守归组
- 通过低置信标记替代过度拟合
- 使用单独的 exclusion 输出，而不是静默丢弃

## 成功标准

当满足以下条件时，第一版实现可视为成功：

- 现有 session 中的 40 张评论截图都可以被 OCR 处理。
- 管线能够输出 block 级证据表、每条有效评论一行的主表、排除表、metadata 和逐屏 OCR 文本文件。
- 评论行可以通过 `source_session_id + sample_group` 关联到对应详情页截图。
- `detail_title_text` 和 `detail_shop_name` 已成功回填到评论行上。
- 无效评论模式会被排除到单独表中，并带有明确的 `exclude_reason`。
- 代码覆盖纯函数测试和 mock CLI 测试。
