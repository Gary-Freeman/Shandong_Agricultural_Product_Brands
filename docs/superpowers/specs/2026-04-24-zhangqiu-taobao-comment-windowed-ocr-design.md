# 章丘大葱淘宝评论页分窗 OCR 设计

## 背景

在第一版评论页 OCR 管线中，系统直接对整张淘宝评论长截图运行 RapidOCR，然后再按 OCR block 做评论切分。实际验证表明，这一策略在当前数据上存在根本问题：

- 单张评论页截图高度普遍在 `6000-19000px` 之间，中位数约 `14053.5px`
- 整图 OCR 会严重失真，最底层 `ocr_text_by_screenshot.csv` 中已经出现大量乱码、伪中文和错位 block
- 后续评论切分会把这些错误 block 继续拼成候选评论，导致：
  - `raw_comment_text` 与真实评论内容明显不符
  - 条数与肉眼可见评论条数明显对应不上

对同一张原图的局部裁块做对照实验后，RapidOCR 对小块评论区的识别质量明显优于整张超长图。因此本设计将评论 OCR 管线改为：

**先对长图做纵向分窗裁切，再对每个窗口单独 OCR，最后跨窗口去重并汇总。**

本设计是对上一版整图评论 OCR 方案的替代，而不是在旧方案上继续微调阈值。

## 目标

为 `2026-04-23` 这批章丘大葱淘宝人工评论长截图构建一条分窗 OCR 管线，使系统能够：

1. 将每张 `comment` 长截图裁成多个可复核的窗口图
2. 对每个窗口图单独运行 OCR
3. 在窗口级别提取评论候选
4. 对跨窗口重复评论进行审计式去重
5. 输出一张最终的评论级 CSV，同时保留完整证据链

## 非目标

本设计不包括：

- 额外采集新的评论截图
- 抓取商品的全量评论
- 对评论做情感分析、主题分析或研究编码
- 改写现有淘宝 `comments/` 目标表逻辑
- 做复杂的图像级评论卡片检测或目标检测模型
- 改动已存在的详情页顶部 OCR 逻辑

## 输入数据

源 session：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/
```

本次只处理其中 `page_type == comment` 的截图，即：

```text
01_comment_01.jpg
02_comment_01.jpg
...
40_comment_01.jpg
```

详情页回填数据来自：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv
```

评论与详情页的 join key 仍然是：

```text
source_session_id + sample_group
```

## 核心方案

### 总流程

新的评论 OCR 流程分为四段：

1. **长图切窗**
   - 将每张评论长图裁成多个固定高度、固定步长的纵向窗口图

2. **窗口级 OCR**
   - 对每个窗口图单独运行 RapidOCR
   - 保存窗口图 OCR blocks 和窗口 OCR 原文

3. **窗口级评论抽取**
   - 在每个窗口内部进行评论候选归组和字段抽取
   - 生成带窗口来源信息的候选评论行

4. **跨窗口去重与汇总**
   - 对相邻窗口重叠区域产生的重复评论做去重
   - 输出最终 `taobao_comment_raw_ocr.csv`
   - 保留去重审计记录

### 为什么使用固定滑窗而不是评论卡片检测

第一版修复优先选择固定滑窗，原因是：

- 实现成本更低
- 行为更可预测
- 更容易做 A/B 验证
- 可以直接复用现有 OCR 与字段抽取框架
- 不引入新的图像检测不确定性

如果后续仍存在大量窗口内切分错误，再考虑引入更细的评论卡片检测逻辑。

## 分窗参数

第一版窗口参数固定为：

```text
window_height = 2400
step = 1600
overlap = 800
```

解释：

- `window_height`：每个窗口图的高度
- `step`：下一个窗口相对上一个窗口起点向下移动的距离
- `overlap = window_height - step`：相邻窗口的重叠区域高度

### 选择依据

之所以选 `2400 / 1600`，是基于以下约束：

- 整图高度通常在 `10000-19000px`，整图 OCR 已证明不可靠
- 局部裁块在 `1900-2400px` 高度范围内已经能明显恢复正确评论文本
- 相邻窗口需要保留足够重叠，覆盖“带图片或追评”的单条高评论块
- 与更保守的 `2200 / 1400` 相比，`2400 / 1600` 能减少窗口总数和重复记录

### 裁切逻辑

对于一张原图：

1. 第一个窗口：
   - `top = 0`
   - `bottom = 2400`

2. 每次向下移动 `1600px`

3. 若最后剩余部分不足一个完整 step，仍然补最后一个窗口，并尽量向底部贴齐，保证图像尾部不会漏掉

4. 不做横向裁切，窗口始终保留原图完整宽度

## 窗口命名与中间产物

窗口文件名格式固定为：

```text
01_comment_01_w01.jpg
01_comment_01_w02.jpg
01_comment_01_w03.jpg
```

不采用 `01_comment_01020304` 这类连写格式，因为后者不便程序解析和人工核查。

### 目录结构

输出目录：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/
```

目录结构扩展为：

```text
comments/20260423_taobao_search_filtered_recapture/
├── windows/
│   ├── 01/
│   │   ├── 01_comment_01_w01.jpg
│   │   ├── 01_comment_01_w02.jpg
│   │   └── ...
│   ├── 02/
│   └── ...
├── screens/
│   ├── 01/
│   │   ├── ocr.txt
│   │   ├── 01_comment_01_w01.ocr.txt
│   │   ├── 01_comment_01_w02.ocr.txt
│   │   └── ...
│   ├── 02/
│   └── ...
├── ocr_text_by_screenshot.csv
├── taobao_comment_raw_ocr.csv
├── taobao_comment_exclusion_sample.csv
├── taobao_comment_dedupe_audit.csv
└── metadata.json
```

### 中间产物保留策略

窗口裁图将**长期保留在磁盘中**，不做临时文件即删处理。原因是：

- 窗口图本身就是 OCR 证据
- 去重或抽取出错时，需要直接回查窗口图
- 当前存储空间不是约束

## 窗口级证据输出

### `ocr_text_by_screenshot.csv`

沿用 block 级几何字段，并新增窗口来源字段：

```text
source_session_id
sample_group
page_type
capture_index
source_comment_image
window_id
window_index
window_top
window_bottom
block_index
text
confidence
bounds
left
top
right
bottom
center_x
center_y
screenshot_path
```

其中：

- `source_comment_image`：原始长图文件名，例如 `01_comment_01.jpg`
- `window_id`：例如 `01_comment_01_w03`
- `window_index`：窗口序号
- `window_top/window_bottom`：窗口在原图中的纵向范围
- `screenshot_path`：窗口图相对路径，而非原始长图路径

### `screens/<sample_group>/<window>.ocr.txt`

每个窗口单独保存 OCR 原文，例如：

```text
screens/01/01_comment_01_w01.ocr.txt
screens/01/01_comment_01_w02.ocr.txt
```

此外保留一个聚合版：

```text
screens/01/ocr.txt
```

该文件可用于快速浏览整个样本组下所有窗口 OCR 的串联文本。

## 主输出表

### `taobao_comment_raw_ocr.csv`

最终仍然是一条评论一行，但增加窗口来源与去重字段：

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
source_comment_image
window_id
window_index
window_top
window_bottom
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
dedupe_key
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

规则：

- `detail_title_text`、`detail_shop_name` 仍然只从详情页 OCR 回填
- `comment_id` 必须是最终去重后的唯一评论键
- `window_*` 字段用于保留这条评论最终来自哪个窗口
- `dedupe_key` 用于审计去重逻辑

## 排除输出表

### `taobao_comment_exclusion_sample.csv`

字段保持上一版思路不变，但增加窗口来源字段：

```text
brand_slug
brand_name
platform
source_session_id
sample_group
comment_screenshot_file
screenshot_path
source_comment_image
window_id
window_index
window_top
window_bottom
candidate_index
excluded_text
exclude_reason
source_text
parser_version
notes
```

### 排除原因

至少保留以下原因：

- `default_positive_review`
- `too_short_generic`
- `navigation_or_filter_text`
- `shop_or_product_noise`
- `duplicate_stitch_fragment`
- `truncated_without_body`
- `no_comment_body`

其中，`duplicate_stitch_fragment` 在新版里主要用于窗口内或窗口边缘的局部碎片，而非跨窗口正式去重。

## 去重设计

### 去重目标

由于窗口之间有 `800px` 重叠，同一条评论通常会在相邻两个窗口中重复出现。系统需要在保留证据的前提下，把重复候选合并成一条最终评论。

### `dedupe_key`

第一版 `dedupe_key` 由以下字段归一化拼接：

```text
sample_group
raw_user_text
raw_comment_time_text
raw_comment_text
```

归一化规则：

- 去掉多余空格
- 统一全角半角
- 弱化常见标点差异
- `raw_comment_text` 只取前 `24-30` 个字符参与 key

### 去重分层

#### 高置信重复

满足以下条件之一时，视为高置信重复：

- `raw_user_text + raw_comment_time_text + raw_comment_text` 基本一致
- `dedupe_key` 完全一致

这类重复可直接合并。

#### 中置信重复

满足以下特征时，视为中置信重复：

- 用户名为空或缺失
- `raw_comment_text` 高度一致
- 窗口来源相邻
- `window_top/window_bottom` 显示该条评论位于 overlap 区域

这类重复允许自动合并，但需要记录到去重审计表。

#### 低置信重复

当文本相似但字段不完整、相邻窗口关系不强、或评论时间不一致时：

- 不自动合并
- 两行都保留

### 重复保留策略

若判定为同一条评论，优先保留：

1. `parse_confidence` 更高的
2. `raw_comment_text` 更长的
3. 评论字段更完整的
4. `comment_source_text` 更长的
5. 若仍相同，保留 `window_index` 更小的

### 去重审计表

新增：

```text
taobao_comment_dedupe_audit.csv
```

字段：

```text
sample_group
kept_comment_id
dropped_window_id
dropped_comment_source_text
dedupe_key
dedupe_reason
```

用途：

- 保留被折叠掉的重复候选证据
- 便于判断是 dedupe 错误还是 OCR 错误

## 详情页回填

详情页关联逻辑不变：

```text
source_session_id + sample_group
```

从详情页 OCR 输出回填：

- `detail_screenshot_file`
- `detail_title_text`
- `detail_shop_name`

不回填价格。

## 代码结构

继续沿用现有评论 OCR 脚本，不新开第三条命令。

### `scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py`

职责扩展为：

- 长图切窗
- 窗口 metadata 构建
- 窗口级 OCR block 标准化
- 窗口级评论抽取
- 跨窗口去重
- 去重审计写出

### `scripts/taobao/06_extract_comments_from_screenshots_ocr.py`

职责扩展为：

- 读取 session
- 为每张原始评论图切窗
- 对每个窗口单独 OCR
- 汇总窗口级候选
- 去重后写出最终结果

## 测试策略

更新现有测试文件，而不是新开新的测试模块。

### `tests/taobao/test_comment_ocr.py`

新增覆盖：

- 固定参数滑窗切图逻辑
- 最后一个窗口贴底补齐
- 窗口 metadata 正确性
- 窗口级 OCR block 标准化
- 同一评论在相邻窗口重复时的去重
- `taobao_comment_dedupe_audit.csv` 写出

### `tests/taobao/test_comment_ocr_cli.py`

新增覆盖：

- `windows/` 输出目录创建
- 默认路径与 detail-top 依赖路径
- 从 mock window OCR 到最终汇总输出
- overlap 重复候选去重后的行数验证

## 风险与已知限制

### 1. 仍然可能存在窗口内切分错误

虽然分窗会明显改善 OCR，但窗口内的评论切分仍然依赖规则，特别是：

- 用户名识别不稳定
- 时间和 SKU 行可能被拆散
- 图标和按钮可能仍混入 OCR blocks

### 2. 详情页回填依赖 detail-top OCR 质量

如果某个 `sample_group` 的 `detail_top` 结果为空，那么评论表里的 `detail_title_text` / `detail_shop_name` 也会为空。这不是评论管线的新问题，而是上游依赖质量问题。

### 3. 固定窗口参数不是最终真理

`2400 / 1600` 是本批数据上的推荐初始值。若后续在其它批次上复用，可能需要重新校准。

## 成功标准

本次分窗 OCR 重构成功的标志是：

1. 与整图 OCR 版本相比，`raw_comment_text` 可读性明显提升
2. 抽样检查时，评论条数更接近肉眼可见评论数
3. 相邻窗口产生的明显重复评论被合并
4. 每条最终评论都能回溯到：
   - 原始长图
   - 窗口图
   - 窗口 OCR 原文
   - OCR block 证据
5. 全量测试通过，且真实批次产出完整

## 结论

当前评论页 OCR 的根本问题不是简单阈值设置，而是“整张超长图直接 OCR”这一策略本身不适合本批淘宝评论截图。

本设计通过“固定滑窗裁切 -> 窗口级 OCR -> 窗口级抽取 -> 跨窗口去重”的方式，把问题拆解为更稳定、可验证、可审计的阶段处理流程，并保留完整证据链，为后续继续提升评论抽取质量提供明确基础。
