# 拼多多列表页半自动采集设计说明

## 1. 背景

本项目已经围绕“品牌级数据管线”组织淘宝数据，淘宝流程采用 `01_raw -> 02_clean -> 03_targets` 的分阶段结构。拼多多网页版可见内容较少，不适合作为第一版采集入口；拼多多 App 在安卓模拟器中可见的商品列表内容更完整，因此第一版采用安卓模拟器上的半自动采集方案。

用户已确认第一版目标是拼多多搜索结果列表页 MVP，而不是一次性覆盖商品详情页和评论页。商品详情页、评论页、抓包接口解析和 OCR 增强都作为后续迭代。

## 2. 已确认方案

采用“证据链采集器”方案：

1. 用户手动打开 MuMu 模拟器、登录拼多多、搜索品牌关键词，并停留在商品列表页。
2. 脚本进入人机协作循环，每次按 Enter 采集当前屏。
3. 脚本保存当前屏截图、UI XML、UI 文本节点 CSV，并尝试从 XML 中解析商品候选。
4. 用户手动滚动到下一屏，再按 Enter 继续。
5. 采集结束后，脚本生成 session 级 raw CSV，并追加或汇总到品牌级 raw CSV。

该方案保留人工操作登录、验证码、页面滚动和异常状态处理，脚本只负责低频、可见页面的数据整理和证据归档。

## 3. 设计目标

第一版只解决一个问题：在拼多多 App 搜索结果列表页上，稳定采集当前可见商品卡片的核心文本，并保留可复核证据。

成功后应当得到：

- 每次采集 session 的截图、XML 和文本节点证据。
- 每屏解析出的商品标题、价格文本、热度文本等核心字段。
- 品牌级 `pinduoduo_listings_raw.csv`，后续 `02_clean` 可直接读取。
- 不依赖 OCR、不依赖 Charles 抓包、不依赖自动滚动。

## 4. 范围与边界

### 4.1 本阶段范围

- 平台：拼多多 App。
- 设备：安卓模拟器，当前已验证 MuMu 模拟器可通过 ADB 连接。
- 页面：搜索结果商品列表页。
- 采集方式：手动搜索和滚动，脚本按屏采集。
- 数据来源：`uiautomator dump` 导出的 UI XML 为主，截图为证据，可选 OCR 为增强。
- 字段口径：核心字段优先，后续逐步加宽。

### 4.2 明确不做

- 不自动登录拼多多。
- 不绕过验证码、滑块、风控或权限弹窗。
- 不自动高频滚动。
- 不在第一版进入商品详情页。
- 不在第一版采集商品评论。
- 不把 Charles 抓包或接口解析作为主流程依赖。
- 不承诺获得商品 ID、商品 URL、真实成交额或完整店铺字段。

## 5. 当前环境验证

已在当前工作站完成一次拼多多列表页诊断采集：

- MuMu ADB 路径：`C:\Program Files\Netease\MuMu\nx_device\12.0\shell\adb.exe`
- 推荐设备号：`127.0.0.1:16384`
- 拼多多包名：`com.xunmeng.pinduoduo`
- `uiautomator dump` 可正常导出：`/sdcard/window_dump.xml`
- 当前屏 UI XML 中识别到 44 个可见文本节点

当前页面中，XML 已能直接读到商品标题、下单人数、价格、全店总售、本店已拼、服务标签等文本。商品标题节点具有较稳定特征：

- `resource-id`: `com.xunmeng.pinduoduo:id/tv_title`
- `class`: `android.widget.TextView`

因此第一版以 XML 主解析为宜，OCR 只作为可选增强。

## 6. 目录结构

拼多多目录沿用淘宝的分阶段思想，但 `01_raw` 内增加 session 证据包：

```text
data/brands/<brand_slug>/pipelines/pinduoduo/listings/01_raw/
  sessions/
    <session_id>/
      metadata.json
      screens/
        0001/
          screen.png
          window.xml
          ui_text_nodes.csv
          ocr.txt
        0002/
          screen.png
          window.xml
          ui_text_nodes.csv
          ocr.txt
      pinduoduo_listings_raw_session.csv
  pinduoduo_listings_raw.csv
```

说明：

- `sessions/<session_id>/` 保存一次采集的完整证据链。
- `screens/<screen_index>/` 保存单屏证据。
- `pinduoduo_listings_raw_session.csv` 是本次采集解析出的结构化候选。
- `pinduoduo_listings_raw.csv` 是品牌级 raw 汇总文件，供后续清洗读取。
- `ocr.txt` 仅在 OCR 启用且运行成功时生成，否则留空或不生成。

## 7. 脚本组件

第一版新增 `scripts/pinduoduo/`：

```text
scripts/pinduoduo/
  _adb.py
  _xml_parser.py
  _listing_session.py
  01_capture_listings_manual.py
```

### 7.1 `_adb.py`

职责：

- 检查 ADB 可执行文件是否存在。
- 检查指定设备是否在线。
- 调用 `uiautomator dump`。
- 调用 `screencap -p`。
- 将模拟器中的截图和 XML pull 到本地 session 目录。

默认设备可以使用 `127.0.0.1:16384`，但命令行必须允许覆盖。

### 7.2 `_xml_parser.py`

职责：

- 读取 `window.xml`。
- 提取文本节点、`class`、`resource-id`、`bounds`。
- 将 `bounds` 解析为 `left`、`top`、`right`、`bottom`。
- 识别商品标题节点。
- 根据坐标把标题附近文本归并到商品卡片候选。
- 输出结构化候选记录。

该模块不访问 ADB，也不写文件，便于用真实 XML 样本做单元测试。

### 7.3 `_listing_session.py`

职责：

- 创建 session 目录。
- 写入 `metadata.json`。
- 写入每屏 `ui_text_nodes.csv`。
- 写入 session 级 CSV。
- 采集结束后追加或汇总到品牌级 `pinduoduo_listings_raw.csv`。
- 对品牌级 raw CSV 做保守去重。

### 7.4 `01_capture_listings_manual.py`

人机协作入口。示例命令：

```powershell
python scripts/pinduoduo/01_capture_listings_manual.py `
  --brand-slug zhangqiu_dacong `
  --search-keyword 章丘大葱 `
  --device 127.0.0.1:16384
```

交互流程：

```text
请确认模拟器已停留在拼多多商品列表页。
按 Enter 采集当前屏，输入 q 结束。
```

每采一屏后，脚本提示用户手动滚动到下一屏，再按 Enter 继续。

## 8. 字段设计

第一版 `pinduoduo_listings_raw.csv` 固定以下字段：

```text
brand_slug
platform
search_keyword
session_id
screen_index
card_index
raw_title
raw_price_text
raw_heat_text
raw_service_text
source_text
title_bounds
card_bounds
screenshot_path
xml_path
ocr_path
capture_time
parser_version
notes
```

字段说明：

- `brand_slug`：品牌 slug，例如 `zhangqiu_dacong`。
- `platform`：固定为 `pinduoduo`。
- `search_keyword`：用户手动搜索的关键词。
- `session_id`：一次采集 session 的唯一标识。
- `screen_index`：当前屏序号，从 `1` 开始。
- `card_index`：当前屏内商品卡片序号，从 `1` 开始。
- `raw_title`：XML 中识别出的商品标题原文。
- `raw_price_text`：商品卡片附近的价格文本原文，例如 `¥ 5.9`。
- `raw_heat_text`：下单、已拼、已抢、全店总售等热度文本原文。
- `raw_service_text`：先用后付、坏了包赔、限购等服务或活动文本。
- `source_text`：归并到该卡片的全部附近文本拼接结果。
- `title_bounds`：标题节点原始 bounds。
- `card_bounds`：解析器推断的卡片区域 bounds。
- `screenshot_path`：当前屏截图路径。
- `xml_path`：当前屏 XML 路径。
- `ocr_path`：可选 OCR 文本路径；未启用时为空。
- `capture_time`：当前屏采集时间。
- `parser_version`：解析规则版本，第一版为 `pdd_listing_xml_v1`。
- `notes`：解析异常、人工标记或后续补充说明。

## 9. XML 解析规则

第一版使用保守规则：

1. 提取所有非空文本节点，并保留坐标。
2. 优先用 `resource-id == com.xunmeng.pinduoduo:id/tv_title` 识别商品标题。
3. 过滤明显非商品标题区域，例如顶部搜索框、排序栏、筛选标签。
4. 根据标题节点坐标推断商品所在列和纵向区间。
5. 将标题下方、同列、距离较近的文本归入同一商品卡片。
6. 在归并文本中识别：
   - 价格文本：包含 `¥` 或与价格节点相邻的数字。
   - 热度文本：包含 `人下单`、`已拼`、`已抢`、`全店总售` 等关键词。
   - 服务文本：包含 `先用后付`、`坏了包赔`、`限购`、`立减` 等关键词。
7. 解析不到价格或热度时仍保留标题和证据路径，不丢弃记录。

该规则允许后续根据真实样本逐步加宽，不在第一版强行追求完整字段。

## 10. OCR 与 Charles

### 10.1 OCR

OCR 是可选增强层，不是第一版必需依赖。

默认行为：

- 不配置 OCR 时，流程照常运行。
- `metadata.json` 记录 `ocr_enabled: false`。
- `ocr_path` 字段为空。

后续增强：

- 如果本机安装 OCR，可额外生成每屏 `ocr.txt`。
- OCR 结果先只作为证据保存，不覆盖 XML 主解析字段。

### 10.2 Charles 抓包

Charles 抓包可作为可选观察模式，但不进入第一版主流程。

设计预留：

- `metadata.json` 可记录 `charles_session_path`。
- `metadata.json` 可记录 `network_capture_notes`。

约束：

- 主采集结果不依赖 Charles。
- 不在第一版解析接口数据。
- 不把 token、cookie、手机号等敏感字段写入项目数据。

## 11. 错误处理

第一版必须处理以下情况：

1. ADB 不存在  
   直接提示 ADB 路径配置问题，不创建半截 session。

2. 设备不在线  
   提示运行 `adb devices -l`，并显示当前使用的 `--device`。

3. XML 导出失败  
   当前屏标记失败，保留错误日志，允许用户决定继续或退出。

4. 截图失败  
   当前屏标记失败，不写入商品候选。

5. 当前屏无标题节点  
   保存截图和 XML，CSV 写 0 条，并提示可能停在非列表页或页面尚未加载完成。

6. 品牌级 raw CSV 已存在  
   追加后按 `session_id + screen_index + card_index + raw_title` 做去重，避免同一 session 重复写入。

7. OCR 未配置  
   不报错，只记录未启用。

## 12. 测试策略

第一版测试聚焦可自动验证的纯逻辑部分：

1. XML 节点解析测试
   - 能解析 `bounds`。
   - 能提取非空文本节点。
   - 能识别 `tv_title` 标题节点。

2. 商品卡片归并测试
   - 标题、价格、热度文本能按坐标归并。
   - 顶部排序栏和筛选标签不被识别为商品。

3. Session 写入测试
   - 能创建 session 目录。
   - 能写 `metadata.json`。
   - 能写 `ui_text_nodes.csv`。
   - 能写 session CSV。

4. 品牌级 raw CSV 测试
   - 能追加 session 结果。
   - 能去重。
   - 已存在文件不会被整表覆盖丢失。

不把真实 ADB 连接作为单元测试依赖。ADB 采集通过本机手工验证完成。

## 13. 验收标准

第一版完成时，应满足以下条件：

1. 用户在 MuMu 中手动停留在拼多多“章丘大葱”搜索结果页后，脚本能连续采集多屏。
2. 每屏都保存 `screen.png`、`window.xml`、`ui_text_nodes.csv`。
3. 每屏可解析出当前可见商品的标题，并尽量解析价格或热度文本。
4. 能生成 `pinduoduo_listings_raw_session.csv`。
5. 能生成或更新品牌级 `pinduoduo_listings_raw.csv`。
6. OCR 未安装时流程正常运行。
7. 采集结果可以通过截图和 XML 回溯验证。
8. 后续 `02_clean` 可以直接读取品牌级 raw CSV，而不需要重新连接模拟器。

## 14. 后续迭代

第一版完成后，可以按以下顺序扩展：

1. 基于 raw CSV 实现 `listings/02_clean` 清洗脚本。
2. 加强价格、销量/热度文本解析，生成数值代理字段。
3. 引入 OCR 增强截图中文字识别。
4. 尝试商品详情页半自动采集。
5. 尝试评论页半自动采集。
6. 将 Charles 抓包结果作为旁路诊断资料，而不是主采集依赖。
