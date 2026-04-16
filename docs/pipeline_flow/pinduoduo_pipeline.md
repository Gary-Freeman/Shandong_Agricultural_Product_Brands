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
