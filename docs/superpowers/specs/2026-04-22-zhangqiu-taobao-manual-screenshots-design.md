# 章丘大葱淘宝人工截图归档设计

## 背景

由于淘宝详情页和评论区自动化采集推进困难，当前需要先产出一小批可复核的数据证据。根目录 `章丘大葱/` 中已有一批人工截图文件，命名规则为每个样本组两张图：

- `NN_detail_01.jpg`：商品详情页截图
- `NN_comment_01.jpg`：商品评论区截图

本批截图是新的淘宝人工采集数据，与现有 `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`、`taobao_comment_targets.csv`、`product_id_registry.csv` 暂不建立对应关系，也不追加、覆盖或回写旧数据。

## 目标

1. 将根目录 `章丘大葱/` 中的 40 组人工截图纳入现有品牌数据结构。
2. 清楚区分这批新截图和旧的自动化列表/目标表数据。
3. 保留原始截图作为证据，并提供轻量索引，方便后续人工复核、OCR 或结构化提取。
4. 暂不设计商品字段提取表，避免过早锁定后续分析字段。

## 不做范围

- 不修改 `data/master/brands_master.csv`。
- 不修改或重建旧的淘宝 listing、comment target、product registry 数据。
- 不假设 `01` 到 `40` 对应任何旧商品 ID。
- 不进行 OCR、人工录入或商品字段抽取。
- 不将截图直接拆入现有 `product_pages/` 或 `comments/` 自动化采集目录。

## 推荐目录结构

将截图归档到章丘大葱品牌下的淘宝人工截图分支：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/
  metadata.json
  screenshot_manifest.csv
  screenshots/
    01_detail_01.jpg
    01_comment_01.jpg
    ...
    40_detail_01.jpg
    40_comment_01.jpg
```

命名含义：

- `manual_screenshots`：表示该分支专门存放人工截图证据，不混入自动化采集产物。
- `01_raw`：表示截图是原始证据层，不在此阶段做清洗或字段提取。
- `sessions/20260422_taobao_search_filtered`：表示这是一批在 2026-04-22 从淘宝筛选搜索结果中人工进入页面后截取的样本。
- `screenshots/`：存放原始 JPG 文件。

## 元数据文件

### `metadata.json`

记录批次级信息，建议字段如下：

```json
{
  "brand_slug": "zhangqiu_dacong",
  "brand_name": "章丘大葱",
  "platform": "taobao",
  "stage_name": "manual_screenshots",
  "session_kind": "taobao_search_filtered_manual_screenshots",
  "session_id": "20260422_taobao_search_filtered",
  "capture_method": "manual_screenshot",
  "sample_group_count": 40,
  "expected_pages_per_group": ["detail", "comment"],
  "source_directory": "章丘大葱",
  "relationship_to_existing_data": "new_independent_sample_not_linked_to_existing_targets",
  "notes": "Screenshots are independent from existing Taobao listing and comment target tables."
}
```

### `screenshot_manifest.csv`

建立截图级索引，只描述截图文件本身，不抽取商品内容。建议字段如下：

```text
sample_group,page_type,capture_index,file_name,relative_path,brand_slug,brand_name,platform,capture_method,source_batch,notes
01,detail,01,01_detail_01.jpg,screenshots/01_detail_01.jpg,zhangqiu_dacong,章丘大葱,taobao,manual_screenshot,20260422_taobao_search_filtered,
01,comment,01,01_comment_01.jpg,screenshots/01_comment_01.jpg,zhangqiu_dacong,章丘大葱,taobao,manual_screenshot,20260422_taobao_search_filtered,
```

字段说明：

- `sample_group`：人工截图组号，来自文件名前两位。
- `page_type`：`detail` 或 `comment`。
- `capture_index`：同一页面类型下的截图序号，本批固定为 `01`。
- `relative_path`：相对当前 session 目录的截图路径。
- `source_batch`：批次 ID，保持与 session ID 一致。
- `notes`：预留人工备注，例如截图缺失、页面异常、评论页未加载等。

## 数据流

1. 检查根目录 `章丘大葱/` 中的截图文件是否符合 `NN_detail_01.jpg` / `NN_comment_01.jpg` 命名规则。
2. 为每个 `NN` 校验是否同时存在详情页和评论页截图。
3. 创建目标 session 目录。
4. 将截图复制到 `screenshots/`，保留根目录原文件，避免误删原始来源。
5. 生成 `metadata.json`。
6. 生成 `screenshot_manifest.csv`。
7. 做最小验证：文件数量、组数、manifest 行数、缺失配对检查。

## 错误处理

- 若出现无法解析命名的 JPG 文件，先不移动到正式 `screenshots/`，在执行结果中列出。
- 若某个组缺少 `detail` 或 `comment`，仍可归档已有截图，但必须在 manifest 的 `notes` 中标记缺失项。
- 若目标 session 已存在，默认不覆盖；需要人工确认后再决定是否新建带后缀的 session。
- 若后续发现截图和商品 ID 的对应关系，只新增映射表，不反写旧目标表。

## 验证

本次归档完成后至少检查：

- `screenshots/` 中应有 80 张 JPG。
- 应有 40 个 `sample_group`。
- 每个 `sample_group` 应有 1 条 `detail` 和 1 条 `comment`。
- `screenshot_manifest.csv` 应有 80 行数据。
- 工作区中旧的 listing、comment target、master 数据不应因为本次归档被修改。

## 后续扩展

如果后续需要从截图中提取结构化信息，可以基于 manifest 另建提取表，例如：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_extract/
  taobao_manual_screenshot_product_extract.csv
```

该表再记录商品标题、店铺名、价格、销量、评论摘要等字段。当前阶段不创建该表。
