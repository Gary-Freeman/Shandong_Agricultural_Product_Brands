# 山东农业品牌项目

本项目围绕“品牌级数据管线”组织，目前主要分为两条研究线：

- `01_brand_perception_satisfaction`：面向社交媒体与电商评论的文本分析。
- `02_sales_performance`：面向电商平台商品页与销量表现的分析。

## 目录结构

- `data/brands/<brand_slug>/pipelines/`：各品牌在不同平台下的分步骤数据管线输出，包括原始、清洗和目标数据。
- `data/brands/<brand_slug>/studies/`：分析视图、笔记本、图表和研究结果等内容。
- `data/master/`：跨品牌主数据表，包括 27 个品牌总表及其派生的品牌注册表。
- `scripts/<platform>/`：各平台通用的采集、清洗和目标构建脚本。
- `docs/`：数据说明、流程文档和研究备忘。
- `outputs/`：跨品牌的汇总输出结果。
- `archive/`：历史脚本、已退役中间文件或存档资料。
- `references/external_repos/`：下载保存的第三方参考仓库，仅用于对照和实现参考。

## 主数据与配置

- `data/master/brands_master.csv`：27 个品牌的源主表。
- `data/master/brand_catalog.csv`：由主表派生出的标准化品牌目录，包含 slug、关键词、类别和状态等字段。
- `config/brands.yaml`：当前已经在 `data/brands/` 下初始化完成、可以直接进入流程处理的活跃品牌配置。

## 淘宝流程

1. 将原始商品列表导出文件放入 `pipelines/taobao/listings/01_raw/`。
2. 将商品列表清洗结果输出到 `pipelines/taobao/listings/02_clean/`。
3. 基于清洗结果生成评论采集目标，输出到 `pipelines/taobao/listings/03_targets/` 和 `pipelines/taobao/comments/01_seed_from_listings/`。
4. 后续基于目标表中的商品 ID 和商品 URL 继续采集商品页与评论。

## 当前活跃品牌

- `zhangqiu_dacong`
- `boshan_mihoutao`
- `laiwu_heizhu`
- `huangdao_lanmei`

## 拼多多半自动列表采集

拼多多第一版采集依赖安卓模拟器中的可见列表页。请先在 MuMu 中打开拼多多，完成登录并搜索目标关键词，然后运行下面的命令开始采集：

```bash
python scripts/pinduoduo/01_capture_listings_manual.py --brand-slug zhangqiu_dacong --search-keyword 章丘大葱 --device 127.0.0.1:16384
```

脚本每次按 `Enter` 采集当前屏，用户手动滚动到下一屏后继续采集。输出位于 `data/brands/<brand_slug>/pipelines/pinduoduo/listings/01_raw/`，其中会包含 session 级证据包和品牌级 raw 汇总文件。
