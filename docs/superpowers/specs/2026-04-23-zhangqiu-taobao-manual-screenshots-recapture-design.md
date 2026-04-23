# 章丘大葱淘宝人工截图重新采集替换设计

## 背景

2026-04-22 已将 `章丘大葱/` 中的淘宝人工截图归档为：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/
```

后续复核发现该批详情页截图不完整，缺少关键字段，不能作为正式人工截图证据继续使用。2026-04-23 已重新采集一批截图，当前源目录实际为：

```text
章丘大葱 (1)/章丘大葱/
```

该目录下有 80 张 JPG，仍为 40 组商品样本，每组包含：

- `NN_detail_01.jpg`
- `NN_comment_01.jpg`

本次设计采用用户确认的替换口径：昨天批次直接作废删除，不再作为归档证据保留；今天批次作为新的正式人工截图批次进入数据结构。

## 目标

1. 删除已归档的 `20260422_taobao_search_filtered` 批次目录。
2. 用 2026-04-23 重新采集批次建立新的正式 session。
3. 保持新截图与旧淘宝 listing、comment target、product registry 完全隔离。
4. 继续只把轻量索引和批次元数据纳入 Git，不提交大体量 JPG 截图。
5. 保留根目录源文件夹，除非用户另行明确要求删除源目录。

## 不做范围

- 不修改 `data/master/brands_master.csv`。
- 不修改 `data/master/product_id_registry.csv`。
- 不修改 `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`。
- 不修改 `data/brands/zhangqiu_dacong/pipelines/taobao/comments/`。
- 不回写任何旧商品 ID 或评论目标表。
- 不做 OCR、人工录入或商品字段抽取。
- 不重写 Git 历史；昨天已提交过的轻量元数据会通过新提交删除。

## 目录策略

### 删除旧批次

删除整个已归档 session：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/
```

这会移除：

- 昨天的 `metadata.json`
- 昨天的 `screenshot_manifest.csv`
- 昨天归档目录下本地保存的 `screenshots/*.jpg`

根目录原始来源 `章丘大葱/` 暂不删除。

### 新增今天批次

将今天重新采集的截图归档为：

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/
  metadata.json
  screenshot_manifest.csv
  screenshots/
    01_detail_01.jpg
    01_comment_01.jpg
    ...
    40_detail_01.jpg
    40_comment_01.jpg
```

新批次源目录为：

```text
章丘大葱 (1)/章丘大葱/
```

`screenshots/*.jpg` 继续受 `.gitignore` 规则忽略，只作为本地原始证据保存。

## 元数据策略

新的 `metadata.json` 继续沿用现有人工截图归档脚本生成的字段，并建议在后续实施时补充或保留以下语义：

```json
{
  "brand_slug": "zhangqiu_dacong",
  "brand_name": "章丘大葱",
  "platform": "taobao",
  "stage_name": "manual_screenshots",
  "session_kind": "taobao_search_filtered_manual_screenshots",
  "session_id": "20260423_taobao_search_filtered_recapture",
  "capture_method": "manual_screenshot",
  "sample_group_count": 40,
  "screenshot_file_count": 80,
  "source_directory": "章丘大葱 (1)/章丘大葱",
  "relationship_to_existing_data": "new_independent_sample_not_linked_to_existing_targets",
  "replacement_note": "Recaptured on 2026-04-23 because 2026-04-22 detail screenshots were incomplete."
}
```

如果当前脚本不支持 `replacement_note` 参数，本次可以先不扩展脚本；用现有 `notes` 字段记录同等信息即可。

## 索引表策略

新的 `screenshot_manifest.csv` 仍只记录截图级信息，不抽取商品内容。字段继续保持：

```text
sample_group,page_type,capture_index,file_name,relative_path,brand_slug,brand_name,platform,capture_method,source_batch,notes
```

关键口径：

- `sample_group` 只是人工截图组号，不对应旧 `product_id`。
- `source_batch` 使用 `20260423_taobao_search_filtered_recapture`。
- 40 个组都应有 1 条 `detail` 和 1 条 `comment`。
- 若发现缺失配对，停止归档并回到用户确认，不把不完整批次作为正式批次提交。

## 数据流

1. 复核新源目录 `章丘大葱 (1)/章丘大葱/` 是否存在。
2. 校验新源目录下共有 80 张 JPG。
3. 校验 40 个 `sample_group` 均同时具备 `detail` 和 `comment`。
4. 删除旧归档 session `20260422_taobao_search_filtered`。
5. 运行现有归档脚本，将新源目录写入 `20260423_taobao_search_filtered_recapture`。
6. 验证新 session 下本地 JPG 为 80 张。
7. 验证新 `screenshot_manifest.csv` 为 80 行、40 组、`detail/comment` 各 40 行。
8. 验证旧 session 路径不存在。
9. 验证旧淘宝 listing、comments、master 数据未被修改。
10. 提交删除旧轻量元数据和新增新轻量元数据的变更。

## 错误处理

- 如果新源目录不存在，停止执行，不删除旧批次。
- 如果新源目录不是 80 张 JPG，停止执行，不删除旧批次。
- 如果任一组缺少 `detail` 或 `comment`，停止执行，不删除旧批次。
- 如果旧 session 删除失败，停止执行，不创建新 session。
- 如果新 session 已存在，停止执行，由用户决定是否删除重建或改用新 session ID。
- 如果 Git status 显示旧淘宝 listing、comments、master 路径被修改，停止执行并排查。

## 验证标准

替换完成后应满足：

- `20260422_taobao_search_filtered/` 不存在。
- `20260423_taobao_search_filtered_recapture/metadata.json` 存在。
- `20260423_taobao_search_filtered_recapture/screenshot_manifest.csv` 存在。
- `20260423_taobao_search_filtered_recapture/screenshots/` 下本地 JPG 数量为 80。
- `screenshot_manifest.csv` 有 80 行数据、40 个 `sample_group`。
- 每个 `sample_group` 正好有 1 条 `detail` 和 1 条 `comment`。
- `screenshots/*.jpg` 不进入 Git 暂存区。
- Git 暂存区只包含旧 session 轻量文件删除、新 session 轻量文件新增，以及必要的文档或计划文件。

## 后续扩展

本次只解决人工截图证据替换。后续若要从截图中提取商品标题、价格、规格、产地、评论摘要等字段，应在单独的 `02_extract/` 阶段设计结构化提取表，不在本次替换中混做。
