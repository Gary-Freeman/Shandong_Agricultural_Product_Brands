# 淘宝手机端人工截图通用化设计

## 背景

当前淘宝人工截图 OCR 流程建立在章丘大葱这批已规范命名的数据之上，输入前提较强：

- 已经存在标准 session 目录
- 已经存在 `screenshot_manifest.csv`
- 每个 `sample_group` 固定为 `1` 张详情页截图 + `1` 张评论页截图

莱芜黑猪这批新数据不满足这些前提：

- 原始截图仍位于仓库根目录 `laiwu_heizhu_jpg/`
- 文件名尚未重命名为既有规范
- 同时混有超长截图和单张短截图
- 单张短截图按时间顺序采集，且一个商品可能包含多张详情页和多张评论页

因此，当前章丘大葱的淘宝详情页与评论页 OCR 脚本虽然已经可用，但还不能直接推广到“手机淘宝人工截图”这一更一般的输入形态。

本设计的目标，是在现有 OCR 脚本之前新增一个通用的截图标准化层，并将后续详情页 OCR / 评论页 OCR 从“固定一对一”改造为“按 manifest 消费多页”。

## 目标

构建一条适用于手机淘宝人工截图的通用输入规范与 OCR 消费方式，使系统能够：

1. 自动区分长截图与单张短截图
2. 从原始文件名中提取时间戳并排序
3. 自动识别截图属于详情页还是评论页
4. 将连续的多张详情页和多张评论页归并为同一个 `sample_group`
5. 为后续详情页 OCR 和评论页 OCR 生成统一的 `screenshot_manifest.csv`
6. 让现有详情页与评论页 OCR 脚本兼容“长截图 + 短截图”“单页 + 多页”两类输入

## 非目标

本设计不包括：

- 新增淘宝自动化采集或滚动截图能力
- 修改拼多多相关流水线
- 引入复杂的版面检测模型
- 在本阶段完成评论去重、商品去重或跨组去重
- 在本阶段接入下游研究分析逻辑
- 依赖人工先重命名莱芜黑猪原始截图

## 输入类型

本设计支持两类手机淘宝截图输入。

### 1. 长截图

长截图通常由系统滚动拼接生成，图像高度远高于普通手机屏幕。当前样本中可见：

- 高度大于 `5000px`
- 一张图通常对应一个完整页面

在第一版设计中，长截图通过图片高度直接判定，无需额外视觉分析。

### 2. 单张短截图

单张短截图为人工逐页截图，当前莱芜黑猪样本中高度稳定在约 `3168px`。其特点为：

- 一张图只覆盖页面中的一个局部状态
- 一个商品可能有多张详情页截图
- 同一个商品后面可能继续跟着多张评论页截图
- 顺序依赖截图时间戳，而不是文件名中人工编号

## 总体方案

通用化方案分为三层：

1. **截图标准化层**
   - 从原始截图目录生成标准 session 目录与 manifest

2. **页面识别与分组层**
   - 按高度判定长/短截图
   - 按时间戳排序
   - 识别 `detail` / `comment`
   - 切分 `sample_group`

3. **OCR 消费层**
   - 详情页 OCR 与评论页 OCR 改为读取标准化后的 manifest
   - 从“一组一页”改为“一组多页”

这样可以把“文件组织问题”和“OCR 解析问题”拆开，避免后续脚本承担过多职责。

## 核心决策

### 决策一：先做标准化 manifest，再复用 OCR

不将“长短截图判定、排序、页面识别、分组”直接写进现有 OCR 脚本。  
原因：

- 现有详情页 OCR 与评论页 OCR 已有稳定输入契约
- 将输入整理前置，后续脚本可以继续围绕 manifest 开发
- 未来更换品牌时，只需重跑标准化层
- 风险和职责边界更清晰

### 决策二：用图片高度区分长截图与短截图

长截图与短截图的第一版判定规则直接依赖图片高度：

- `image_height >= long_screenshot_threshold` 判为 `long`
- `image_height < long_screenshot_threshold` 判为 `short`

阈值不写死在文档中某一个高度常数名义值，而作为可配置参数暴露在标准化脚本中。  
默认值建议设为 `5000px`，并继续保留为可配置参数，使当前 `3168px` 的单张截图与 `11914px+` 的长截图能够稳定分离。

### 决策三：短截图分组遵循“先详情，后评论，再开新组”

短截图按时间戳排序后，采用状态机分组：

- 连续 `detail` 截图进入当前组的详情序列
- 连续 `comment` 截图进入当前组的评论序列
- 如果当前组已经进入评论阶段后，又遇到新的 `detail`，则开启下一个 `sample_group`

因此一个组允许出现：

```text
01_detail_01
01_detail_02
01_detail_03
01_comment_01
01_comment_02
```

但不允许在同一组内出现：

```text
detail -> comment -> detail
```

后一种情况将作为“新商品开始”的信号。

## 标准化 session 设计

### 输入

标准化脚本直接读取任意原始截图目录，例如：

```text
laiwu_heizhu_jpg/
```

### 输出位置

标准化后输出到品牌目录下的标准 session 路径，而不是继续从仓库根目录消费原始图片。  
建议目录形态延续现有淘宝手工截图结构：

```text
data/brands/<brand_slug>/pipelines/taobao/manual_screenshots/01_raw/sessions/<session_id>/
```

### 输出文件

至少写出以下产物：

```text
metadata.json
screenshot_manifest.csv
screenshots/<normalized_file_name>.jpg
```

其中：

- `screenshots/` 下保存规范化后的文件名
- `raw_source_file` 保留原始文件名，确保可追溯
- 原始截图可以复制进入标准目录，不依赖原位置长期稳定存在

## manifest 结构

在保留既有字段兼容性的前提下，新增或明确以下字段。

### 兼容保留字段

- `sample_group`
- `page_type`
- `capture_index`
- `file_name`
- `relative_path`
- `brand_slug`
- `brand_name`
- `platform`
- `capture_method`
- `source_batch`
- `notes`

### 新增字段

- `source_timestamp`
  - 从原始文件名解析出的时间戳，作为排序依据
- `screen_form`
  - `long` / `short`
- `page_index_within_group`
  - 该页在组内的自然顺序
- `raw_source_file`
  - 原始截图文件名
- `page_role_phase`
  - `detail_phase` / `comment_phase`
- `page_count_hint`
  - 可选，用于记录该组内当前页所属阶段的页序信息

第一版仍保留 `capture_index`，但其语义从“固定一页”调整为“该 `page_type` 在组内的页序号”。

## 时间戳排序

时间排序完全依赖文件名中的截图时间戳。  
标准化脚本需要从类似以下文件名中提取时间：

```text
Screenshot_2026-04-25-00-16-30-89_090d9ae461b065ca11c329abb9cd0d70.JPG
Screenshot_2026-04-23-11-52-45-50.JPG
```

排序规则：

1. 先解析完整时间戳
2. 按时间升序排序
3. 若时间戳完全相同，再按原始文件名排序

如果文件无法解析出合法时间戳，不进入正常排序主链，而是写入异常记录。

## 页面类型识别

页面识别目标仅是判定截图属于：

- `detail`
- `comment`
- `unknown`

第一版不追求用完整字段级 OCR 来判页，而采用轻量级规则识别。

### 详情页特征信号

优先使用如下信号组合：

- 价格区
- 已售 / 销量
- SKU 或规格选项
- 店铺区
- `进店`
- 服务/配送文案

### 评论页特征信号

优先使用如下信号组合：

- `全部评价`
- `有图`
- `追评`
- `商家回复`
- 用户名/会员标识/等级
- 评论时间

### 识别策略

页面识别应采用“规则优先、保守判定”：

- 有足够详情页信号则判 `detail`
- 有足够评论页信号则判 `comment`
- 信号不足或冲突时判 `unknown`

`unknown` 页面不直接丢弃，应进入 manifest 并标注异常，供人工复核。

## 分组规则

### 长截图

长截图仍进入同一套 manifest 结构。  
第一版兼容策略如下：

- 若排序后表现为 `detail -> comment`，则与当前章丘数据一致，形成一个组
- 若未来出现 `detail -> detail -> comment` 或更多页，也允许归入同组
- 若出现 `comment -> detail`，则结束前一组并开启新组

也就是说，长截图在分组逻辑上并不特殊，只是在“截图形态”字段上标记为 `long`。

### 短截图

短截图分组使用状态机：

1. 初始状态等待页面
2. 遇到 `detail`，创建新组并进入 `detail_phase`
3. 在 `detail_phase` 中继续遇到 `detail`，追加到当前组
4. 在 `detail_phase` 中遇到 `comment`，切换到 `comment_phase`
5. 在 `comment_phase` 中继续遇到 `comment`，追加到当前组
6. 在 `comment_phase` 中再次遇到 `detail`，关闭当前组并开启新组
7. 遇到 `unknown` 时不强行吞并，标记异常并保留顺序证据

### 异常分组

以下情况应被标记到 metadata 或异常清单中：

- 组内只有评论，没有详情
- 组内只有详情，没有评论
- 首张图就是 `comment`
- 组内出现连续 `unknown`
- 同一组内分组状态无法确定

这些异常不应直接阻断产物写出，但必须可追踪。

## 详情页 OCR 改造

现有详情页 OCR 脚本基于“每组只有一张详情页图”的假设。  
改造后需要变为“每组可有多张详情页图”。

### 保持不变的部分

- 顶部主信息区 band 切分思路
- 字段抽取规则
- 输出 CSV 的主字段结构

### 需要改动的部分

- 读取 manifest 时不再只消费一张 `detail`
- 一个 `sample_group` 中允许多张 `detail`
- 短截图详情图应逐张 OCR，再汇总成组级详情记录

### 组内汇总策略

详情组级记录仍只输出一行。  
字段汇总顺序建议为：

1. 信息更完整的值优先
2. 若完整度接近，则较早页优先
3. 冲突值保留到 `notes` 或原始证据中，不静默覆盖

这样可以兼容“第一张图看标题价格，第二张图看店铺区”的短截图情况。

## 评论页 OCR 改造

现有评论页 OCR 脚本同样基于“每组只有一张评论页图”的假设。  
改造后需要支持一组多张评论页截图逐张提取。

### 保持不变的部分

- 单张评论截图 OCR block 标准化
- 评论候选项归组
- 评论字段抽取
- exclusion 样本输出

### 需要改动的部分

- 一个 `sample_group` 中允许多张 `comment`
- 对每张评论图分别运行 OCR
- 将所有有效评论行汇总输出
- 详情回填一律通过 `source_session_id + sample_group` 完成，不依赖固定详情文件名

### 输出要求

每条评论行保留：

- `comment_screenshot_file`
- `screenshot_path`
- `sample_group`
- 组级详情回填字段

这样即使同一组中存在多张评论图，评论来源仍然可审计。

## 错误处理

### 页面识别不确定

- 写入 manifest
- `page_type = unknown`
- 在 `notes` 或 metadata 中标记原因

### 时间戳无法解析

- 不进入正常排序主链
- 写入异常清单
- 不静默修正

### 缺少成对页面

允许存在：

- 只有详情、没有评论
- 只有评论、没有详情

但必须记录到 metadata 中，不应伪造配对关系。

### OCR 阶段缺少详情回填

评论 OCR 若找不到对应详情记录：

- 不中断整批处理
- 详情回填字段留空
- 在该评论记录 `notes` 或 metadata 中写明缺失原因

## 测试策略

至少覆盖以下测试面。

### 标准化层测试

- 根据图片高度判定 `long` / `short`
- 文件名时间戳解析与排序
- 短截图状态机分组
- 长截图兼容旧的一对一结构
- `unknown` 页面保留而非丢弃

### 详情页 OCR 测试

- 同组多张详情图的汇总逻辑
- 旧的一对一输入仍然通过
- 短截图详情页只覆盖局部区域时仍能得到稳定组级结果

### 评论页 OCR 测试

- 同组多张评论图分别提取评论并合并输出
- 详情字段通过组级 lookup 回填
- 详情缺失时不崩溃

## 文件范围

预计涉及如下文件。

### 新增

- 一个淘宝手机截图标准化脚本
- 对应 core 模块
- 对应单元测试
- 本设计文档

### 改造

- [scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py](/Users/gary_freeman/Documents/Projects/Shandong_Agricultural_Product_Brands/scripts/taobao/05_extract_detail_top_from_screenshots_ocr.py)
- [scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py](/Users/gary_freeman/Documents/Projects/Shandong_Agricultural_Product_Brands/scripts/taobao/05_extract_detail_top_from_screenshots_ocr_core.py)
- [scripts/taobao/06_extract_comments_from_screenshots_ocr.py](/Users/gary_freeman/Documents/Projects/Shandong_Agricultural_Product_Brands/scripts/taobao/06_extract_comments_from_screenshots_ocr.py)
- [scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py](/Users/gary_freeman/Documents/Projects/Shandong_Agricultural_Product_Brands/scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py)

## 迁移策略

迁移分两步进行。

### 第一步

先引入标准化层，并让其能够对莱芜黑猪这批截图生成标准 session 与 manifest。

### 第二步

再把详情页 OCR 与评论页 OCR 改造成读取多页 manifest，确认章丘旧数据仍可跑通，莱芜新数据也可消费。

这样可以先把“输入契约”固定下来，再处理 OCR 消费逻辑，降低联调复杂度。

## 成功标准

当以下条件成立时，视为本设计完成：

1. 原始淘宝手机截图目录可以自动生成标准 session
2. 输出 manifest 能正确区分 `long` / `short`
3. 输出 manifest 能正确识别 `detail` / `comment`
4. 短截图可以按时间顺序形成 `多详情 + 多评论` 的组
5. 章丘旧数据仍兼容现有 OCR 流程
6. 莱芜黑猪新数据可以在不人工重命名的前提下进入同一套 OCR 流程
