# 章丘大葱淘宝重新采集替换 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 删除 2026-04-22 不完整的章丘大葱淘宝人工截图归档批次，并把 2026-04-23 重新采集的完整批次归档为正式 session。

**Architecture:** 复用现有 `scripts/taobao/04_archive_manual_screenshots.py`，不新增采集或解析逻辑。先验证新源目录完整，再删除旧归档 session，最后生成新 session 的 `metadata.json` 和 `screenshot_manifest.csv`；截图 JPG 只作为本地证据保存，继续被 `.gitignore` 忽略。

**Tech Stack:** PowerShell、Python 3.11、现有淘宝人工截图归档脚本、`pytest`。

---

## 文件结构

- 删除目录：`data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/`
  - 作用：移除 2026-04-22 不完整截图批次，包括已提交的轻量元数据和本地 JPG 副本。

- 读取源目录：`章丘大葱 (1)/章丘大葱/`
  - 作用：2026-04-23 重新采集的源截图目录。

- 创建目录：`data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/`
  - 作用：今天重新采集批次的正式归档 session。

- 创建文件：`data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/metadata.json`
  - 作用：新批次元数据。

- 创建文件：`data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshot_manifest.csv`
  - 作用：新批次截图索引表。

- 创建但不提交：`data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshots/*.jpg`
  - 作用：本地原始截图证据，已被 `.gitignore` 忽略。

- 不修改：`data/master/brands_master.csv`
- 不修改：`data/master/product_id_registry.csv`
- 不修改：`data/brands/zhangqiu_dacong/pipelines/taobao/listings/`
- 不修改：`data/brands/zhangqiu_dacong/pipelines/taobao/comments/`

---

### Task 1: 新批次预检

**Files:**
- Read: `章丘大葱 (1)/章丘大葱/`
- Read: `scripts/taobao/04_archive_manual_screenshots.py`
- Read: `tests/taobao/test_archive_manual_screenshots.py`

- [ ] **Step 1: 确认新源目录存在**

Run:

```powershell
Test-Path -LiteralPath '章丘大葱 (1)\章丘大葱'
```

Expected:

```text
True
```

- [ ] **Step 2: 确认新源目录 JPG 数量为 80**

Run:

```powershell
(Get-ChildItem -LiteralPath '章丘大葱 (1)\章丘大葱' -Filter '*.jpg' | Measure-Object).Count
```

Expected:

```text
80
```

- [ ] **Step 3: 确认新源目录总大小为当前观测值**

Run:

```powershell
(Get-ChildItem -LiteralPath '章丘大葱 (1)\章丘大葱' -Filter '*.jpg' | Measure-Object -Property Length -Sum).Sum
```

Expected:

```text
855704022
```

- [ ] **Step 4: 校验命名规则和 detail/comment 配对**

Run:

```powershell
$files = Get-ChildItem -LiteralPath '章丘大葱 (1)\章丘大葱' -Filter '*.jpg'
$groups = $files | Where-Object { $_.Name -match '^(\d{2})_(detail|comment)_\d{2}\.jpg$' } | ForEach-Object {
  [pscustomobject]@{ Group=$Matches[1]; Type=$Matches[2]; Name=$_.Name }
}
$badGroups = $groups | Group-Object Group | Where-Object {
  @($_.Group | Where-Object { $_.Type -eq 'detail' }).Count -ne 1 -or
  @($_.Group | Where-Object { $_.Type -eq 'comment' }).Count -ne 1
}
"matched=$($groups.Count)"
"groups=$(($groups | Group-Object Group).Count)"
"detail=$(($groups | Where-Object Type -eq 'detail').Count)"
"comment=$(($groups | Where-Object Type -eq 'comment').Count)"
"badGroups=$($badGroups.Count)"
```

Expected:

```text
matched=80
groups=40
detail=40
comment=40
badGroups=0
```

- [ ] **Step 5: 跑现有归档脚本测试，确认工具仍可用**

Run:

```powershell
uv run pytest tests/taobao/test_archive_manual_screenshots.py -v
```

Expected:

```text
4 passed
```

---

### Task 2: 删除旧归档 session

**Files:**
- Delete: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/`

- [ ] **Step 1: 确认旧 session 存在**

Run:

```powershell
Test-Path -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered'
```

Expected:

```text
True
```

- [ ] **Step 2: 删除旧 session 目录**

Run:

```powershell
Remove-Item -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered' -Recurse -Force
```

Expected: command exits with code `0`.

- [ ] **Step 3: 确认旧 session 已不存在**

Run:

```powershell
Test-Path -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered'
```

Expected:

```text
False
```

---

### Task 3: 归档 2026-04-23 新批次

**Files:**
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/metadata.json`
- Create: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshot_manifest.csv`
- Create ignored files: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshots/*.jpg`

- [ ] **Step 1: 确认新 session 尚不存在**

Run:

```powershell
Test-Path -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260423_taobao_search_filtered_recapture'
```

Expected:

```text
False
```

- [ ] **Step 2: 运行归档脚本**

Run:

```powershell
uv run python scripts/taobao/04_archive_manual_screenshots.py `
  --repo-root . `
  --source-dir '章丘大葱 (1)\章丘大葱' `
  --brand-slug zhangqiu_dacong `
  --brand-name '章丘大葱' `
  --session-id 20260423_taobao_search_filtered_recapture
```

Expected:

```text
Archived manual screenshots: groups=40 files=80 manifest_rows=80 session_dir=data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260423_taobao_search_filtered_recapture
```

- [ ] **Step 3: 确认新 session 已创建**

Run:

```powershell
Test-Path -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260423_taobao_search_filtered_recapture'
```

Expected:

```text
True
```

---

### Task 4: 验证新归档和旧数据边界

**Files:**
- Read: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/metadata.json`
- Read: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshot_manifest.csv`
- Read: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshots/*.jpg`
- Read status only: `data/master/brands_master.csv`
- Read status only: `data/master/product_id_registry.csv`
- Read status only: `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`
- Read status only: `data/brands/zhangqiu_dacong/pipelines/taobao/comments/`

- [ ] **Step 1: 验证新 session 本地 JPG 数量**

Run:

```powershell
(Get-ChildItem -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260423_taobao_search_filtered_recapture\screenshots' -Filter '*.jpg' | Measure-Object).Count
```

Expected:

```text
80
```

- [ ] **Step 2: 验证新 manifest 行数、组数和页面类型数量**

Run:

```powershell
$manifest = Import-Csv -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260423_taobao_search_filtered_recapture\screenshot_manifest.csv'
"rows=$($manifest.Count)"
"groups=$(($manifest | Group-Object sample_group).Count)"
"detail=$(($manifest | Where-Object { $_.page_type -eq 'detail' }).Count)"
"comment=$(($manifest | Where-Object { $_.page_type -eq 'comment' }).Count)"
```

Expected:

```text
rows=80
groups=40
detail=40
comment=40
```

- [ ] **Step 3: 验证每个组都有 detail 和 comment**

Run:

```powershell
$manifest = Import-Csv -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260423_taobao_search_filtered_recapture\screenshot_manifest.csv'
$badGroups = $manifest | Group-Object sample_group | Where-Object {
  @($_.Group | Where-Object { $_.page_type -eq 'detail' }).Count -ne 1 -or
  @($_.Group | Where-Object { $_.page_type -eq 'comment' }).Count -ne 1
}
$badGroups.Count
```

Expected:

```text
0
```

- [ ] **Step 4: 验证新 metadata 核心字段**

Run:

```powershell
$metadata = Get-Content -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260423_taobao_search_filtered_recapture\metadata.json' -Encoding UTF8 | ConvertFrom-Json
"brand_slug=$($metadata.brand_slug)"
"brand_name=$($metadata.brand_name)"
"platform=$($metadata.platform)"
"session_id=$($metadata.session_id)"
"groups=$($metadata.sample_group_count)"
"files=$($metadata.screenshot_file_count)"
"source_directory=$($metadata.source_directory)"
"missing_pairs=$(@($metadata.missing_pairs.PSObject.Properties).Count)"
```

Expected:

```text
brand_slug=zhangqiu_dacong
brand_name=章丘大葱
platform=taobao
session_id=20260423_taobao_search_filtered_recapture
groups=40
files=80
source_directory=章丘大葱 (1)\章丘大葱
missing_pairs=0
```

- [ ] **Step 5: 验证旧 session 路径不存在**

Run:

```powershell
Test-Path -LiteralPath 'data\brands\zhangqiu_dacong\pipelines\taobao\manual_screenshots\01_raw\sessions\20260422_taobao_search_filtered'
```

Expected:

```text
False
```

- [ ] **Step 6: 验证旧主数据和旧淘宝管线未被修改**

Run:

```powershell
git status --short -- `
  data/master/brands_master.csv `
  data/master/product_id_registry.csv `
  data/brands/zhangqiu_dacong/pipelines/taobao/listings `
  data/brands/zhangqiu_dacong/pipelines/taobao/comments
```

Expected:

```text

```

There should be no output for these paths.

- [ ] **Step 7: 验证 JPG 被忽略，只有轻量文件进入 Git 视野**

Run:

```powershell
git status --short -uall -- data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots
```

Expected includes deleted old lightweight files and new lightweight files:

```text
D  data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json
D  data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv
?? data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/metadata.json
?? data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshot_manifest.csv
```

The command must not show `screenshots/*.jpg`.

---

### Task 5: 提交替换后的轻量归档记录

**Files:**
- Delete from Git: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json`
- Delete from Git: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv`
- Add to Git: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/metadata.json`
- Add to Git: `data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshot_manifest.csv`

- [ ] **Step 1: Stage 整个 manual_screenshots 轻量变更**

Run:

```powershell
git add -- data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots
```

- [ ] **Step 2: 确认没有 JPG 被暂存**

Run:

```powershell
git diff --cached --name-only | rg "manual_screenshots|\.jpg$"
```

Expected:

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/metadata.json
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260422_taobao_search_filtered/screenshot_manifest.csv
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/metadata.json
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/screenshot_manifest.csv
```

The output must not include any `.jpg` path.

- [ ] **Step 3: Commit 替换记录**

Run:

```powershell
git commit -m "data: replace zhangqiu taobao manual screenshot batch"
```

Expected:

```text
4 files changed
```

---

### Task 6: 最终验证

**Files:**
- Read status: repository
- Read latest commit summary
- Run tests: `tests/taobao/test_archive_manual_screenshots.py`
- Run tests: `tests/taobao`

- [ ] **Step 1: 跑归档脚本聚焦测试**

Run:

```powershell
uv run pytest tests/taobao/test_archive_manual_screenshots.py -v
```

Expected:

```text
4 passed
```

- [ ] **Step 2: 跑淘宝测试目录**

Run:

```powershell
uv run pytest tests/taobao -v
```

Expected:

```text
10 passed
```

- [ ] **Step 3: 跑本项目 tests 目录**

Run:

```powershell
uv run pytest tests -v
```

Expected:

```text
140 passed
```

- [ ] **Step 4: 确认目标路径无未提交变更**

Run:

```powershell
git status --short -- data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots
```

Expected:

```text

```

There should be no output for this path.

- [ ] **Step 5: 确认工作区剩余变更均为此前无关内容**

Run:

```powershell
git status --short
```

Expected: output may still include pre-existing unrelated paths such as:

```text
 M data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw/pinduoduo_detail_raw.csv
 M data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/02_extract/pinduoduo_detail_session_summary.csv
?? .vscode/
?? data/brands/boshan_mihoutao/logs/
?? data/brands/boshan_mihoutao/studies/
?? data/brands/huangdao_lanmei/logs/
?? data/brands/huangdao_lanmei/studies/
?? data/brands/laiwu_heizhu/logs/
?? data/brands/laiwu_heizhu/studies/
?? data/brands/tengzhou_malingshu/logs/
?? data/brands/tengzhou_malingshu/pipelines/pinduoduo/details/01_raw/sessions/
?? data/brands/tengzhou_malingshu/studies/
?? data/brands/yicheng_shiliu/logs/
?? data/brands/yicheng_shiliu/studies/
?? data/brands/zhangqiu_dacong/logs/
?? data/brands/zhangqiu_dacong/studies/.gitkeep
?? "章丘大葱 (1)/"
?? "章丘大葱/"
```

The important condition is that the recapture replacement files are committed, while unrelated pre-existing worktree changes remain uncommitted.

---

## Spec 覆盖自检

- 删除旧批次：Task 2 删除并验证 `20260422_taobao_search_filtered` 不存在。
- 新批次归档：Task 3 用 `章丘大葱 (1)\章丘大葱` 归档为 `20260423_taobao_search_filtered_recapture`。
- 新批次完整性：Task 1 和 Task 4 验证 80 张 JPG、40 组、detail/comment 各 40。
- 旧数据隔离：Task 4 Step 6 验证 master、registry、listings、comments 无修改。
- JPG 不进 Git：Task 4 Step 7 和 Task 5 Step 2 验证 `.jpg` 不进入 Git 输出或暂存区。
- 测试：Task 6 跑归档聚焦测试、淘宝测试目录、本项目 `tests/` 目录。
