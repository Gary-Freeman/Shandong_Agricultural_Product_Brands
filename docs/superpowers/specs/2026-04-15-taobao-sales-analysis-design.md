# 淘宝销售表现分析设计说明

## 1. 背景

本项目已经在 [README.md](/e:/Projects/Shandong_Agricultural_Product_Brands/README.md) 中将研究工作拆分为两条主线：

- `01_brand_perception_satisfaction`：品牌认知与满意度文本分析
- `02_sales_performance`：品牌销售表现分析

当前仓库已经具备淘宝商品列表原始导出、清洗和评论采集目标构建的基础流程，见 [docs/pipeline_flow/taobao_pipeline.md](/e:/Projects/Shandong_Agricultural_Product_Brands/docs/pipeline_flow/taobao_pipeline.md)、[scripts/taobao/02_clean_listings.py](/e:/Projects/Shandong_Agricultural_Product_Brands/scripts/taobao/02_clean_listings.py)、[scripts/taobao/03_build_comment_targets.py](/e:/Projects/Shandong_Agricultural_Product_Brands/scripts/taobao/03_build_comment_targets.py)。

本次设计仅聚焦 `02_sales_performance`，目标是在现有框架上补齐“淘宝先做深、后续平台可扩展”的品牌销售分析底座。

## 2. 设计目标

第一阶段要完成的是一套可重复运行、可扩展、可比较的数据产品流程，而不是一次性的论文脚本。它应当回答以下问题：

1. 当前活跃山东农产品区域公用品牌在淘宝上的整体销售表现如何。
2. 不同品牌、不同品类之间的商品供给、价格带和销售代理指标差异如何。
3. 每个品牌的代表性商品、店铺结构和头部商品集中度如何。
4. 后续接入抖音、快手、拼多多时，哪些标准字段和指标可以直接复用。

## 3. 范围与边界

### 3.1 本阶段范围

- 平台范围：仅落地淘宝
- 实现策略：淘宝深挖，其他平台只预留统一字段与接口
- 交付导向：数据产品导向，先形成可复用管线和指标体系
- 指标口径：围绕当前可稳定采集字段设计，不把“真实成交额”作为刚性目标
- 品牌范围：先覆盖当前 `config/brands.yaml` 中 4 个活跃品牌

### 3.2 明确不做

- 不在本阶段同时落地抖音、快手、拼多多采集脚本
- 不承诺获得平台真实成交额、真实支付件数或直播成交后台数据
- 不在本阶段搭建可视化前端看板
- 不将销售分析与评论文本分析混写成同一条实现线

## 4. 现有基础与问题

### 4.1 已有基础

- 主数据已经存在：
  - [data/master/brand_catalog.csv](/e:/Projects/Shandong_Agricultural_Product_Brands/data/master/brand_catalog.csv)
  - [config/brands.yaml](/e:/Projects/Shandong_Agricultural_Product_Brands/config/brands.yaml)
- 品牌目录已经初始化：
  - `data/brands/zhangqiu_dacong/`
  - `data/brands/laiwu_heizhu/`
  - `data/brands/huangdao_lanmei/`
  - `data/brands/boshan_mihoutao/`
- 淘宝列表清洗流程已经存在，但目前更偏品牌个案脚本
- 已有销售分析样例输出：
  - [data/brands/zhangqiu_dacong/studies/02_sales_performance/input_views/taobao_analysis_sample.csv](/e:/Projects/Shandong_Agricultural_Product_Brands/data/brands/zhangqiu_dacong/studies/02_sales_performance/input_views/taobao_analysis_sample.csv)

### 4.2 当前问题

1. 现有淘宝清洗脚本包含品牌特定规则，难以直接复用于 4 个品牌和未来 27 个品牌。
2. 商品列表字段存在中文表头和乱码表头混用问题，需要统一标准化。
3. 当前流程能产出“清洗列表”和“评论目标表”，但缺少稳定的“销售事实表”和“跨品牌汇总表”。
4. 指标命名和输出目录还没有明确区分“平台原始结果”和“研究分析视图”。

## 5. 总体方案

采用 `单平台深挖、跨平台兼容` 的方案：

1. 以淘宝作为第一阶段唯一正式落地平台。
2. 在淘宝内部先形成品牌主数据驱动的标准清洗流程。
3. 基于清洗后的商品列表构建标准化的销售事实表。
4. 基于事实表产出品牌级、品类级、商品级汇总表。
5. 从字段命名开始即使用平台无关的标准字段，为未来扩到其他平台预留映射层。

这是当前最稳妥的方案，因为仓库已经具备淘宝流程基础，且用户已经明确希望优先做可复用的数据底座。

## 6. 数据架构

本设计采用四层结构。

### 6.1 品牌主数据层

来源文件：

- [data/master/brand_catalog.csv](/e:/Projects/Shandong_Agricultural_Product_Brands/data/master/brand_catalog.csv)
- [config/brands.yaml](/e:/Projects/Shandong_Agricultural_Product_Brands/config/brands.yaml)

职责：

- 定义品牌标识、中文名、城市、一级/二级品类
- 提供品牌主关键词、主搜索词、替代搜索词、排除词
- 约束当前活跃品牌范围

### 6.2 平台原始采集层

目录：

- `data/brands/<brand_slug>/pipelines/taobao/listings/01_raw/`

职责：

- 保存每个品牌的淘宝原始搜索结果导出文件
- 不在这一层做分析判断，只保留原始记录

### 6.3 平台标准化层

目录：

- `data/brands/<brand_slug>/pipelines/taobao/listings/02_clean/`
- `data/brands/<brand_slug>/pipelines/taobao/comments/01_seed_from_listings/`
- `data/brands/<brand_slug>/studies/02_sales_performance/input_views/`

关键输出：

1. `taobao_cleaned_full.csv`
   作用：去重、标准化字段、补充品牌元数据、输出分析标记字段
2. `taobao_analysis_sample.csv`
   作用：输出满足最低销量门槛且标题相关性较强的研究样本
   章丘大葱当前口径：为扩大单品牌样本量，`taobao_analysis_sample.csv` 纳入 `is_seed == 1` 和 `is_other_scallion_type == 1` 的记录；这两个字段只作为后续分组、解释和二次过滤标签，不作为当前样本排除条件。当前纳入条件为 `is_relevant_title == 1` 且 `sales_gt_10 == 1`。
3. `comment_targets.csv`
   作用：保持现有评论采集流程不被销售分析重构破坏
4. `taobao_sales_facts.csv`
   作用：作为品牌销售研究的标准事实表

### 6.4 研究视图层

目录：

- `outputs/taobao/active_brands/`

关键输出：

1. `brand_sales_summary.csv`
2. `category_sales_summary.csv`
3. `top_products.csv`

这些输出服务于论文、报告和后续可视化，不直接反写原始采集目录。

## 7. 标准字段设计

销售事实表 `taobao_sales_facts.csv` 至少包含以下字段：

- `brand_id`
- `brand_slug`
- `brand_name_zh`
- `city`
- `category`
- `category_lv1`
- `category_lv2`
- `platform`
- `capture_date`
- `search_keyword`
- `product_id`
- `product_url`
- `product_title`
- `shop_name`
- `shop_url`
- `shop_location`
- `store_type`
- `is_tmall`
- `price`
- `sales_text`
- `sales_volume_est`
- `gmv_proxy`
- `price_band`
- `sales_band`
- `title_contains_all_primary_keywords`
- `title_contains_excluded_keyword`
- `is_relevant_title`
- `source_file`

字段说明：

- `sales_volume_est` 是从商品列表页可见销量文本解析出的销量代理值
- `gmv_proxy` 是 `price × sales_volume_est` 的派生代理值，只用于比较，不等同于真实成交额
- `store_type` 用于区分 `tmall`、`taobao`、`unknown`

## 8. 指标体系

第一阶段指标只使用可稳定从现有列表页导出数据中得到的字段和派生值。

### 8.1 供给规模指标

- 品牌商品数
- 品牌店铺数
- 品牌内有效商品数
- 价格带分布

### 8.2 销售代理指标

- 销量代理值总和
- 中位销量代理值
- 头部商品销量代理值
- `gmv_proxy` 总和
- 头部商品集中度

### 8.3 品牌比较指标

- 不同品牌的商品均价与中位价
- 不同品牌的销量区间结构
- 不同品牌的店铺类型结构
- 不同一级/二级品类的供给和热销差异

## 9. 流程设计

统一流程如下：

1. 从 `01_raw` 读取品牌原始淘宝商品列表
2. 标准化表头并统一为跨品牌可复用字段
3. 根据品牌主数据计算标题相关性、排除词命中和销量门槛标记
4. 产出 `taobao_cleaned_full.csv` 和 `taobao_analysis_sample.csv`
5. 从清洗结果构建 `comment_targets.csv`，保持现有评论线兼容
6. 从清洗结果构建 `taobao_sales_facts.csv`
7. 汇总所有活跃品牌的事实表，产出跨品牌研究视图

## 10. 错误处理与数据质量

系统必须处理以下情况：

1. 原始 CSV 编码不一致
   方案：自动尝试 `utf-8-sig`、`utf-8`、`gb18030`、`gbk`

2. 商品 ID 缺失
   方案：优先读取显式商品 ID，其次从商品 URL 中解析 `id=`

3. 表头乱码
   方案：维护表头别名映射，将中文表头和乱码表头映射到统一标准字段

4. 活跃品牌缺少原始数据
   方案：在批量运行时跳过该品牌并记录 warning，不让整个批次失败

5. 品牌排除词为空
   方案：允许为空，不影响主流程

## 11. 测试策略

实现时至少需要以下测试：

1. 共享工具层测试
   - 表头标准化
   - 销量解析
   - 商品 ID 归一化

2. 清洗逻辑测试
   - 去重规则
   - 品牌关键词命中
   - 排除词过滤

3. 销售事实表测试
   - 品牌元数据补齐
   - 价格带/销量带分箱
   - `gmv_proxy` 计算

4. 汇总报表测试
   - 品牌级汇总
   - 品类级汇总
   - 头部商品表

5. 批量运行测试
   - 多品牌目录遍历
   - 缺失原始数据时跳过
   - 输出文件落位正确

## 12. 验收标准

当以下条件全部满足时，可认为第一阶段销售分析底座完成：

1. 当前 4 个活跃品牌都可以从原始列表数据稳定生成清洗结果和销售事实表。
2. 能稳定生成跨品牌的 `brand_sales_summary.csv`、`category_sales_summary.csv`、`top_products.csv`。
3. 现有评论采集目标生成步骤没有因清洗重构而失效。
4. 研究输出中不把代理指标误写成真实销售额。
5. 目录结构、字段命名和脚本职责足够清晰，便于后续复制到其他平台。
