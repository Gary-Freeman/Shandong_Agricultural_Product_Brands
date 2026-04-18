# 拼多多数据流程

拼多多第一版只覆盖搜索结果列表页。用户在安卓模拟器中手动登录、搜索和滚动，脚本按屏采集当前可见内容，并保存可复核证据，方便后续清洗、抽样复查和扩展到商品详情页、评论页。

## 阶段说明

- `listings/01_raw/sessions/<session_id>/`：一次半自动采集证据包，包含每屏截图、UI XML、UI 文本节点 CSV 和 session 级 raw CSV。
- `listings/01_raw/pinduoduo_listings_raw.csv`：品牌级列表页 raw 汇总文件，供后续清洗读取。
- `listings/02_clean/`：后续清洗输出目录，第一版采集脚本不写入。
- `listings/03_targets/`：后续商品详情页或评论目标表目录，第一版采集脚本不写入。

## 手动采集流程

1. 打开 MuMu 模拟器，确认拼多多已登录。
2. 搜索目标关键词，例如 `章丘大葱`。
3. 停留在搜索结果列表页，确认当前屏内容稳定。
4. 运行采集脚本。
5. 每次按 `Enter` 采集当前屏。
6. 手动向下滚动到下一屏后继续按 `Enter`。
7. 输入 `q` 结束本次采集。

命令示例：

```bash
python scripts/pinduoduo/01_capture_listings_manual.py --brand-slug zhangqiu_dacong --search-keyword 章丘大葱 --device 127.0.0.1:16384
```

## 证据链

每屏至少保存 `screen.png`、`window.xml`、`ui_text_nodes.csv`。OCR 未配置时仍可运行，缺少 OCR 只会少一份辅助证据，不会阻塞第一版流程。Charles 只作旁路观察工具，不是第一版主流程依赖。

## 详情页验证与评论采集 MVP

这一版只做人工打开页面后的采集：脚本不自动点击商品、不自动滚动评论，也不做接口抓包。目标是把清洗后的 `analysis_sample` 和 `review_sample` 变成待验证清单，再把详情页、评论页的截图、XML、可见文本节点和初步结构化字段记录下来，供后续人工复核和规则迭代。

先从清洗样本生成详情页待验证目标表：

```powershell
uv run python scripts/pinduoduo/04_build_detail_targets.py --brand-slug tengzhou_malingshu
```

默认输出：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/listings/03_targets/pinduoduo_detail_targets.csv
```

人工在拼多多里打开某个商品详情页后，启动详情页采集。脚本进入交互模式：按 `Enter` 采当前屏，手动下滑后继续按 `Enter` 采下一屏，输入 `q` 结束。同一个商品的多屏证据会保存在同一个 session 下。

```powershell
uv run python scripts/pinduoduo/05_capture_detail_manual.py `
  --brand-slug tengzhou_malingshu `
  --target-id tengzhou_malingshu_pdd_review_000001 `
  --device 127.0.0.1:16384
```

详情页输出位置：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/details/01_raw/
  pinduoduo_detail_raw.csv
  sessions/<session_id>/
    metadata.json
    pinduoduo_detail_raw_session.csv
    captures/0001/
      screen.png
      window.xml
      ui_text_nodes.csv
    captures/0002/
      screen.png
      window.xml
      ui_text_nodes.csv
```

如果动态详情页因为轮播、倒计时、拼团浮层导致 `uiautomator dump` 报 `could not get idle state`，脚本仍会保留 `screen.png`，同时写入 `xml_error.txt`，并在 raw 记录的 `notes` 里标记 `xml_dump_failed`。这类页面后续可用截图 OCR 或人工复核补字段。

人工进入商品评论页后，采当前屏可见评论：

```powershell
uv run python scripts/pinduoduo/06_capture_comments_manual.py `
  --brand-slug tengzhou_malingshu `
  --target-id tengzhou_malingshu_pdd_review_000001 `
  --device 127.0.0.1:16384
```

评论页输出位置：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/comments/01_raw/
  pinduoduo_comments_raw.csv
  sessions/<session_id>/
    metadata.json
    pinduoduo_comments_raw_session.csv
    captures/0001/
      screen.png
      window.xml
      ui_text_nodes.csv
```

详情页字段初版包括标题、价格、店铺、产地/发货地、销量、服务、规格、评价摘要和全文可见文本。评论页初版只记录当前屏识别到的较长评论文本，并尽量把邻近的日期、规格/SKU 文本挂到最近一条评论上。

详情页多屏采集完成后，运行 session 汇总脚本，把同一个 `target_id + detail_session_id` 的多屏 raw 证据合并成商品级验证摘要：

```powershell
uv run python scripts/pinduoduo/07_summarize_detail_sessions.py --brand-slug tengzhou_malingshu
```

默认输出：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/details/02_extract/pinduoduo_detail_session_summary.csv
```

汇总表会合并标题、价格、店铺、销量、评价数、晒图数和产地证据，并记录产地证据来源：

```text
origin_evidence_source = xml_full_text
```

表示截图中字段可能被省略，但 UI XML 节点拿到了完整文本。若后续通过截图 OCR 或人工复核得到更强证据，可再扩展为 `screenshot_visible` 或 `ocr_text`。
