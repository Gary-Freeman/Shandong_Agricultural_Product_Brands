# 品牌商品列表清洗规则

本文记录当前各品牌商品列表的清洗口径。它首先服务于拼多多列表页清洗，但规则本身尽量写成平台无关，后续淘宝、京东或其它平台采集时可以复用同一套判断逻辑。

## 共同规则

拼多多当前保留三类输出：

```text
<platform>_cleaned_full.csv
<platform>_analysis_sample.csv
<platform>_exclusion_sample.csv
```

- `cleaned_full`：保留所有原始记录，并追加清洗诊断字段。
- `analysis_sample`：进入后续分析的记录。
- `exclusion_sample`：被排除的记录，用于质检和回看误杀。

三者关系：

```text
cleaned_full
├─ exclude_reason 为空   -> analysis_sample
└─ exclude_reason 非空   -> exclusion_sample
```

淘宝当前保留两类输出：

```text
taobao_cleaned_full.csv
taobao_analysis_sample.csv
```

淘宝清洗脚本目前没有单独输出 `taobao_exclusion_sample.csv`。被排除记录仍保留在 `taobao_cleaned_full.csv` 中，可以通过诊断字段回看。

### 标题和价格标准化

拼多多列表页使用：

标题清洗生成两个字段：

- `clean_title`：去掉首尾空白、合并空白。
- `normalized_title`：在 `clean_title` 基础上去掉空格、括号、标点、装饰符号，用于关键词判断和去重。

价格清洗生成两个字段：

- `price_value`：从 `raw_price_text` 中提取出的数字价格。
- `normalized_price`：价格的标准字符串，例如 `59.20` 记为 `59.2`。

如果列表页没有抓到价格：

```text
normalized_price = missing_price
```

淘宝列表页使用：

- `产品名称`：清理空白后用于标题关键词判断。
- `产品价格` -> `price_num`：提取数字价格。
- `付款人数` -> `sales_num_processed`：将 `1万人付款`、`356+人付款` 等文本估算成数值。

### 去重规则

#### 拼多多

列表页阶段没有稳定商品 ID 时，使用：

```text
dedupe_key = normalized_title + "||" + normalized_price
```

同一个 `dedupe_key` 出现多次时，只保留一条进入 `analysis_sample`。其它重复记录进入 `exclusion_sample`，并标记：

```text
exclude_reason = duplicate
```

重复组内优先保留信息更完整的记录：

1. 有价格文本优先。
2. 有热度或销量文本优先。
3. 有服务文本优先。
4. 屏幕序号更靠前、采集时间更早、卡片序号更靠前优先。

价格缺失记录不和有价格记录强行合并。例如：

```text
莱芜黑猪梅花肉生鲜冷冻||missing_price
莱芜黑猪梅花肉生鲜冷冻||58.3
```

这两条在列表页阶段视为两个候选记录，后续有详情页商品 ID 后再合并。

#### 淘宝

淘宝列表页优先使用商品 ID 去重：

```text
item_key = 商品id
```

如果 `商品id` 为空，则尝试从 `商品链接` 中解析：

```text
id=<商品id>
```

有 `item_key` 的记录按 `item_key` 去重，保留第一次出现的记录。没有 `item_key` 的记录退回到：

```text
fallback_key = 产品名称 + "||" + 店铺名称 + "||" + 产品价格
```

淘宝去重目前不产生 `duplicate` 排除样本，而是在 `taobao_cleaned_full.csv` 生成前直接折叠重复记录。

### 排除原因

拼多多当前统一使用这三类：

- `missing_required_product_keyword`：缺少必需产品词。
- `missing_required_geo_keyword`：缺少必需地域词。
- `duplicate`：重复曝光记录。

淘宝当前不输出 `exclude_reason` 字段。分析样本之外的记录，需要通过这些诊断字段判断原因：

- `is_relevant_title`
- `sales_gt_min` 或品牌别名字段，例如 `sales_gt_10`
- `is_seed`
- `is_other_scallion_type`

## 章丘大葱

### 拼多多列表清洗

当前实现：

```text
scripts/pinduoduo/_zhangqiu_dacong_listing_cleaner.py
scripts/pinduoduo/02_clean_zhangqiu_dacong_listings.py
```

#### 进入分析样本的条件

标题必须同时满足：

1. 产品词命中：

```text
大葱
```

2. 地域词至少命中一个：

```text
山东 / 章丘 / 济南
```

判断公式：

```text
is_relevant_title = has_dacong and (has_shandong or has_zhangqiu or has_jinan)
```

#### 诊断字段

```text
has_dacong
has_shandong
has_zhangqiu
has_jinan
has_required_geo
is_relevant_title
is_seed_or_growing_material
```

`is_seed_or_growing_material` 命中：

```text
种子 / 葱苗 / 种苗 / 苗
```

第一版只做诊断，不单独排除。也就是说，`山东大葱种子` 这类标题会进入分析样本，但会被标记出来，方便后续按研究目的再剔除。

#### 当前口径说明

这个口径偏保守：必须有 `大葱`，并且必须有 `山东/章丘/济南` 其中之一。这样可以排除大量无关蔬菜和外地大葱，但可能会误杀少量没有写地域词的相关商品。

### 淘宝列表清洗

当前实现：

```text
scripts/taobao/_listing_cleaner.py
scripts/taobao/02_clean_zhangqiu_dacong_listings.py
```

当前配置：

```text
keyword_a = 章丘
keyword_b = 大葱
exact_phrase = 章丘大葱
min_sales = 10
keyword_a_alias = has_zhangqiu
keyword_b_alias = has_dacong
sales_flag_alias = sales_gt_10
exclude_seed_from_sample = False
exclude_other_scallion_type_from_sample = False
```

进入 `taobao_analysis_sample.csv` 的条件：

```text
is_relevant_title == 1
sales_gt_10 == 1
```

其中：

```text
is_relevant_title = has_zhangqiu and has_dacong
sales_gt_10 = sales_num_processed > 10
```

淘宝章丘大葱当前是宽口径：`is_seed` 和 `is_other_scallion_type` 只作为诊断标签，不从分析样本中排除。

`is_seed` 命中：

```text
种子 / 种苗 / 种籽 / 葱苗 / 苗子 / 葱根 / 葱秧 / 育苗 / 带根 / 根苗 / 菜籽 / 籽种
```

`is_other_scallion_type` 命中：

```text
鸡腿葱 / 羊角葱 / 小香葱 / 沙葱
```

典型保留：

```text
山东章丘大葱新鲜铁杆大葱
章丘大葱礼盒装甜脆鲜葱
章丘大葱种子四季高产
章丘鸡腿葱脆甜新鲜
```

典型排除：

```text
山东大葱新鲜直发
```

排除原因是标题缺少 `章丘`，即 `is_relevant_title == 0`。

淘宝销量估算规则：

- `1万人付款` 估算为 `15000`。
- `1.2万+人付款` 估算为 `12500`。
- `356+人付款` 估算为 `406`。
- `89+人付款` 估算为 `89`。
- `356人付款` 估算为 `356`。

当前口径说明：

淘宝章丘大葱样本受 `付款人数` 影响，低于或等于 10 的商品不会进入 `analysis_sample`。这是为了让淘宝分析样本更偏向有交易信号的商品；拼多多当前列表页暂未解析同等稳定的销量字段，所以拼多多规则没有这个销量门槛。

## 莱芜黑猪

### 拼多多列表清洗

当前实现：

```text
scripts/pinduoduo/_laiwu_heizhu_listing_cleaner.py
scripts/pinduoduo/02_clean_laiwu_heizhu_listings.py
```

#### 进入分析样本的条件

标题必须同时满足：

1. 地域词至少命中一个：

```text
莱芜 / 山东 / 济南
```

2. 产品词至少命中一个：

```text
黑猪 / 黑山猪 / 香肠 / 猪肉 / 肉礼盒 / 五花肉 / 肋排 / 排骨 / 里脊 / 梅花肉 / 后腿肉 / 脊骨 / 猪排 / 猪腿肉
```

判断公式：

```text
is_relevant_title = has_required_geo and has_required_product
```

#### 诊断字段

```text
has_laiwu
has_shandong
has_jinan
has_required_geo
has_heizhu
has_heishanzhu
has_sausage
has_pork_product
has_required_product
is_relevant_title
```

#### 当前口径说明

莱芜黑猪第一版采用相对宽的“莱芜黑猪相关商品”口径：

- `黑猪` 保留。
- `黑山猪` 保留。
- `香肠` 保留。
- `山东 + 香肠` 暂时保留，后续看详情页再决定是否剔除。
- 外地黑猪商品如果没有 `莱芜/山东/济南` 地域锚点，会被排除。

典型保留：

```text
得利斯莱芜黑猪去皮五花肉生鲜
莱芜黑山猪肉礼盒598型
正宗山东莱芜香肠口镇风干五香肠
山东特产风干香肠
```

典型排除：

```text
陕西土黑猪
沂蒙黑猪
金锣黑猪
白荡里黑猪
莱芜方火烧
```

其中 `山东特产风干香肠` 属于待详情页复核样本，不代表最终一定纳入品牌分析。

### 淘宝列表清洗

当前尚未实现莱芜黑猪淘宝专用清洗脚本。

后续实现时，建议以本品牌拼多多规则为起点，并参考淘宝章丘大葱的这些平台侧机制：

- 优先用 `商品id` 或 `商品链接` 中的 `id` 去重。
- 没有商品 ID 时，用 `产品名称 + 店铺名称 + 产品价格` 兜底去重。
- 保留 `sales_num_processed`，并根据研究目的决定是否设置销量门槛。
- 先输出 `taobao_cleaned_full.csv` 和 `taobao_analysis_sample.csv`；如需要质检排除原因，再补 `taobao_exclusion_sample.csv`。

## 迁移到其它平台时

其它平台采集只要能提供类似字段，就可以套用同一套品牌规则：

```text
brand_slug
platform
search_keyword
raw_title
raw_price_text
raw_heat_text
raw_service_text
capture_time
```

迁移时优先保持：

1. 同品牌标题关键词规则尽量一致。
2. 平台能提供商品 ID 时，优先使用平台商品 ID 去重。
3. 没有商品 ID 时，再使用标题、店铺、价格等列表页字段兜底。
4. 价格解析和缺失价格口径尽量一致。
5. `analysis_sample` 和 `cleaned_full` 输出职责一致。
6. 如果输出 `exclusion_sample`，`exclude_reason` 取值尽量一致。

如果新平台能拿到商品 ID、商品链接、店铺 ID，去重规则应优先升级为：

```text
商品 ID
```

或：

```text
店铺 ID + 商品 ID
```

再退回到当前列表页近似规则：

```text
normalized_title + normalized_price
```

## 修改规则时的检查清单

修改任一品牌规则前，先确认：

1. 是否要收窄或放宽产品词。
2. 是否要收窄或放宽地域词。
3. 是否只是诊断字段变化，还是会影响 `analysis_sample`。
4. 是否需要重新生成历史 `02_clean` 输出。
5. 是否需要同步更新对应测试。
6. 是否需要在详情页阶段重新判断列表页暂保留样本。

修改后至少检查：

```powershell
uv run --group dev python -m pytest tests/pinduoduo -v
uv run --group dev python -m pytest tests/taobao -v
uv run --group dev python -m pytest tests -v
```
