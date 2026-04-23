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
scripts/pinduoduo/02_clean_zhangqiu_dacong_listings_core.py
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
scripts/pinduoduo/02_clean_laiwu_heizhu_listings_core.py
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

## 黄岛蓝莓

### 拼多多列表清洗

当前实现：

```text
scripts/pinduoduo/02_clean_huangdao_lanmei_listings_core.py
scripts/pinduoduo/02_clean_huangdao_lanmei_listings.py
```

#### 进入分析样本的条件

标题必须同时满足：

1. 产品词至少命中一个：

```text
蓝莓 / 蓝梅
```

2. 地域词至少命中一个：

```text
黄岛 / 青岛 / 山东
```

3. 不命中种植材料词：

```text
蓝莓苗 / 蓝梅苗 / 树苗 / 盆栽 / 果树 / 地栽 / 带花带果 / 带果发货 / 花盆栽 / 当年结果
```

4. 不命中明显外地产地强锚点：

```text
云南 / 丹东 / 长白山 / 辽宁 / 红河 / 玉溪 / 大兴安岭 / 小兴安岭 / 秘鲁 / 智利 / 进口
```

判断公式：

```text
is_relevant_title =
  has_required_product
  and has_required_geo
  and not is_seed_or_growing_material
  and not has_other_origin
```

#### 诊断字段

```text
has_lanmei
has_lanmei_alt
has_required_product
has_huangdao
has_qingdao
has_shandong
has_required_geo
has_fresh_fruit_signal
is_seed_or_growing_material
is_processed_product
has_other_origin
is_relevant_title
```

`is_processed_product` 命中：

```text
蓝莓干 / 蓝梅干 / 果干 / 干果 / 果酱 / 饮料 / 原浆 / 果汁
```

加工类蓝莓商品不因 `is_processed_product = 1` 被排除。也就是说，`山东蓝莓干`、`青岛蓝莓果酱`、`黄岛蓝莓饮料` 这类标题只要满足产品词和地域词，并且没有外地产地强锚点或种植材料词，就可以进入 `analysis_sample`。

#### 排除原因

黄岛蓝莓当前使用这些 `exclude_reason`：

```text
missing_required_product_keyword
other_origin
missing_required_geo_keyword
seed_or_growing_material
duplicate
```

优先级为：

1. 缺少蓝莓/蓝梅产品词。
2. 命中明显外地产地强锚点。
3. 缺少黄岛/青岛/山东地域词。
4. 命中蓝莓苗、盆栽、果树等种植材料词。
5. 通过标题和价格近似去重后被丢弃的重复记录。

#### 当前口径说明

黄岛蓝莓第一版采用“宽地域锚点 + 明确排除项”的口径。原因是拼多多搜索结果中标题很少直接写 `黄岛`，但会出现 `青岛` 或 `山东`，如果强制要求 `黄岛` 会误杀大量潜在相关样本。

典型保留：

```text
山东青岛蓝莓当季鲜果颗大果粉足酸甜
山东花香蓝莓鲜果当季高山现摘新鲜水果
F6青岛蓝莓大果现摘现发新鲜直达
山东蓝莓干独立包装酸甜零食
青岛蓝莓原浆果汁饮料125ml
黄岛蓝莓果酱无添加早餐面包涂抹酱
```

典型排除：

```text
云南蓝莓新鲜水果当季鲜果
丹东蓝莓新鲜大蓝莓
长白山野生蓝梅干
山东青岛蓝莓苗果树当年结果盆栽
蓝莓鲜果大果顺丰包邮
```

其中 `蓝莓鲜果大果顺丰包邮` 因缺少 `黄岛/青岛/山东` 地域词被排除；如果后续通过详情页或店铺信息证明其产地相关，再在详情页阶段补充复核。

### 淘宝列表清洗

当前尚未实现黄岛蓝莓淘宝专用清洗脚本。

后续实现时，建议沿用本品牌拼多多口径，但优先使用淘宝商品 ID 去重，并结合淘宝列表页的店铺、发货地、付款人数等字段进一步复核地域和商品形态。

## 博山猕猴桃

### 拼多多列表清洗

当前实现：
```text
scripts/pinduoduo/02_clean_boshan_mihoutao_listings_core.py
scripts/pinduoduo/02_clean_boshan_mihoutao_listings.py
```

本批数据来自截图 OCR 回收，不使用已污染的 XML raw：
```text
data/brands/boshan_mihoutao/pipelines/pinduoduo/listings/01_raw/ocr_recovered/<session_id>/pinduoduo_listings_raw_ocr.csv
```

默认入口会优先选择最新的 `ocr_recovered/*/pinduoduo_listings_raw_ocr.csv`；没有 OCR 回收文件时才回退到常规 `01_raw/pinduoduo_listings_raw.csv`。

当前额外输出一个人工复核样本：
```text
pinduoduo_review_sample.csv
```

#### 进入分析样本的条件

标题必须同时满足：

1. 产品信号至少命中一个：
```text
猕猴桃 / 奇异果 / 猕猴 / 碧玉
```

其中 `猕猴` 用于兼容 OCR 截断，例如 `正宗绿心猕猴`。`徐香` 只作为诊断字段，不作为产品保留信号。

2. 地域或地方品种信号至少命中一个：
```text
博山 / 淄博 / 山东 / 碧玉
```

`碧玉` 视为淄博/博山地方品种锚点；即使标题没有完整识别出 `猕猴桃`，只要命中 `碧玉` 且没有排除项，也可以进入分析样本。

3. 不命中苗木/种植材料词：
```text
树苗 / 果苗 / 苗木 / 猕猴桃苗 / 桃苗 / 苗公 / 苗母 / 嫁接 / 带花苞 / 花苞 / 带土 / 带叶 / 公母 / 同株 / 爬藤 / 当年结果 / 盆栽
```

4. 不命中明确外地产地或外地品种强锚点：
```text
陕西 / 周至 / 眉县 / 蒲江 / 修文 / 四川 / 贵州 / 泰山 / 天星 / 红阳 / 金艳 / 海沃德
```

5. 不命中 `徐香`。

`徐香` 是强排除项；即使标题同时出现 `山东` 或 `猕猴桃`，也不进入 `analysis_sample`。

判断公式：
```text
is_relevant_title =
  has_required_product
  and has_required_geo
  and not is_seed_or_growing_material
  and not has_other_origin
  and not has_xuxiang
  and not is_ocr_noise_or_promo_only
```

#### 诊断字段

```text
has_mihoutao
has_qiyiguo
has_mihou_truncated
has_green_heart
has_red_heart
has_biyu
has_xuxiang
has_required_product
has_boshan
has_zibo
has_shandong
has_required_geo
has_fresh_fruit_signal
is_seed_or_growing_material
has_other_origin
is_ocr_noise_or_promo_only
is_relevant_title
```

#### 排除原因

博山猕猴桃当前使用这些 `exclude_reason`：
```text
seed_or_growing_material
other_origin
xuxiang_variety
ocr_noise_or_promo_only
missing_required_product_keyword
missing_required_geo_keyword
duplicate
```

优先级为：
1. 命中树苗、果苗、嫁接、带花苞等种植材料词。
2. 命中 `徐香`。
3. 命中陕西、周至、眉县等外地产地强锚点。
4. 标题基本只有促销或 OCR 噪声。
5. 缺少产品信号。
6. 缺少地域/地方品种信号。
7. 重复记录。

#### 当前口径说明

这个口径偏保守，尤其适用于 OCR 回收数据。它会保留明确的博山碧玉样本，例如：
```text
博山碧玉绿心猕猴桃当季
实惠新鲜现摘博山碧玉绿
```

会排除：
```text
正宗徐香绿心猕猴桃
山东徐香绿心猕猴桃新鲜现摘
正宗陕西绿心猕猴桃香甜
奇异耐寒绿心南北方嫁接 博山爬藤一号果苗猕猴桃
【甜爆了】 夏日优惠
```

`pinduoduo_review_sample.csv` 用于人工查看 OCR 截断但可能有研究价值的行，例如只有鲜果信号、产品信号或地域信号不完整的标题。它不进入正式分析样本。

### 淘宝列表清洗

当前尚未实现博山猕猴桃淘宝专用清洗脚本。
后续实现时，建议沿用本品牌拼多多规则，但优先使用淘宝商品 ID 去重，并结合发货地、店铺信息、销量字段复核 OCR/标题阶段无法确认的地域归属。

## 峄城石榴

### 拼多多列表清洗

当前实现：

```text
scripts/pinduoduo/02_clean_yicheng_shiliu_listings_core.py
scripts/pinduoduo/02_clean_yicheng_shiliu_listings.py
```

输入使用常规人工滑动采集得到的列表页 raw：

```text
data/brands/yicheng_shiliu/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv
```

输出保持和其它品牌一致：

```text
pinduoduo_cleaned_full.csv
pinduoduo_analysis_sample.csv
pinduoduo_exclusion_sample.csv
pinduoduo_review_sample.csv
```

#### 进入分析样本的条件

峄城石榴第一版使用“宽纳入地方加工品，严剔除苗木和外地来源”的口径。标题进入 `analysis_sample` 需要同时满足：

1. 命中石榴产品或本地产业链信号：

```text
石榴 / 石榴汁 / 石榴酒 / 果酒 / 红酒 / NFC果汁 / 饮料 / 气泡饮料 / 石榴岩茶 / 石榴乌龙茶 / 石榴酥 / 石榴煎饼
```

2. 命中峄城/枣庄地域或本地企业/产业信号：

```text
峄城 / 枣庄 / 美果来 / 亚太 / 榴城庄 / 益正元 / 冠世榴园 / 大马牙
```

其中 `美果来` 是强保留信号。已确认它是峄城本地石榴加工企业，因此标题只要包含 `美果来`，就同时补足产品信号和地域/产业信号；除非标题命中明确无关商品，否则进入分析样本。

3. 不命中苗木/种植材料：

```text
树苗 / 果树 / 石榴树 / 石榴苗 / 苗木 / 盆栽 / 庭院 / 地栽 / 嫁接 / 带土 / 带叶 / 当年结果 / 老桩 / 耐寒 / 抗冻 / 南北方种植 / 种子 / 种植
```

苗木和种植材料是强剔除项。即使标题同时出现 `山东枣庄` 或 `大马牙`，只要卖的是树苗、盆栽、庭院果树或种植材料，也不进入分析样本。

4. 不命中排他性外地来源。当前外地来源词包括：

```text
新疆 / 和田 / 喀什 / 陕西 / 临潼 / 蒙阳 / 河阴 / 泰山 / 皮亚曼 / 会理 / 蒙自 / 广西 / 四川 / 云南
```

如果标题同时有强本地信号，例如 `枣庄峄城突尼斯软籽石榴鲜果`，外地品种词不直接剔除；但没有本地信号的 `陕西临潼软籽甜石榴`、`新疆和田喀什石榴` 会剔除。

5. 不命中明显无关商品词，例如：

```text
芒果干 / 饼干 / 王老吉 / 扒鸡 / 垃圾袋 / 鼠标垫 / 鞋袜 / 指甲剪 / 哈密瓜 / 六味地黄 / 衣服玩具日用品
```

判断公式：

```text
is_relevant_title =
  has_required_product
  and has_required_geo
  and not is_seed_or_growing_material
  and not has_other_origin
  and not is_noise_or_unrelated_product
```

#### 诊断字段

```text
has_shiliu
has_meiguolai
has_local_company_signal
has_required_product
has_yicheng
has_zaozhuang
has_shandong
has_required_geo
has_fresh_fruit_signal
is_processed_product
product_form
is_seed_or_growing_material
has_other_origin
is_noise_or_unrelated_product
is_relevant_title
```

`product_form` 当前取值：

```text
juice
wine
tea
snack
fresh
unknown
```

其中 `juice` 包括石榴汁、NFC 果汁、气泡饮料、小青柠等；`wine` 包括石榴酒、果酒、红酒；`tea` 包括石榴岩茶、石榴乌龙茶；`snack` 包括石榴煎饼、石榴酥、蛋卷等地方加工食品。

#### 排除原因

峄城石榴当前使用这些 `exclude_reason`：

```text
seed_or_growing_material
other_origin
noise_or_unrelated_product
missing_required_product_keyword
missing_required_geo_keyword
duplicate
```

优先级为：

1. 苗木、盆栽、庭院果树、嫁接、种子等种植材料。
2. 没有强本地信号时命中外地来源。
3. 明显无关商品。
4. 缺少石榴产品或本地产业链信号。
5. 缺少峄城/枣庄/本地企业或产业信号。
6. 标题和价格近似去重后的重复记录。

#### 当前输出口径

当前批次 `pinduoduo_listings_raw.csv` 共 223 行，清洗后：

```text
full=223
analysis=41
exclusion=182
review=19
```

分析样本中 `美果来` 命中 16 行。`product_form` 分布为：

```text
juice      19
unknown    10
wine        8
tea         2
snack       2
```

典型保留：

```text
枣庄特产峄城亚太石榴酒甘呗水滴瓶石榴果酒微醺高颜值
美果来石榴汁枣庄冠世榴
枣庄峄城美果来NFC果汁1
美果来100%石榴汁 酸甜味 240毫升每瓶 礼盒装 枣庄特产
枣庄峄城 新款石榴乌龙茶
美果来 石榴煎饼
【枣庄特产 】石榴岩茶礼
```

典型排除：

```text
山东枣庄大马牙石榴树苗盆栽庭院地栽抗冻硬籽甜石榴苗南北方种植
特大石榴树苗无籽当年结
陕西临潼软籽甜石榴兵马
新疆正宗和田喀什石榴外
芒果干 / 垃圾袋 / 鼠标垫 / 指甲剪等无关商品
```

`pinduoduo_review_sample.csv` 用于人工复核只缺一侧信号但可能有研究价值的标题，例如只有 `山东特产`、只有 `石榴汁`、或标题被截断的加工品。它不进入正式分析样本。

## 滕州马铃薯

### 拼多多列表清洗

当前实现：

```text
scripts/pinduoduo/02_clean_tengzhou_malingshu_listings_core.py
scripts/pinduoduo/02_clean_tengzhou_malingshu_listings.py
```

输入使用常规人工滑动采集得到的列表页 raw：

```text
data/brands/tengzhou_malingshu/pipelines/pinduoduo/listings/01_raw/pinduoduo_listings_raw.csv
```

输出保持和其它品牌一致：

```text
pinduoduo_cleaned_full.csv
pinduoduo_analysis_sample.csv
pinduoduo_exclusion_sample.csv
pinduoduo_review_sample.csv
```

#### 清洗口径

滕州马铃薯使用“强标题进入分析，山东土豆和截断标题进入复核”的方案 B。原因是拼多多会把 `马铃薯` 同义扩展成 `土豆`，并且部分商品标题不写 `滕州/枣庄`，但详情页可能显示枣庄产地或发货地。

#### 进入分析样本的条件

标题进入 `analysis_sample` 需要同时满足：

1. 命中马铃薯/土豆产品信号：

```text
马铃薯 / 土豆 / 小土豆 / 新土豆 / 大土豆 / 黄皮土豆 / 黄心土豆 / 黄皮黄心 / 沙地土豆 / 迷你土豆 / 洋芋
```

2. 命中本地强地域信号：

```text
滕州 / 枣庄
```

3. 不命中种植材料：

```text
种薯 / 土豆种 / 马铃薯种 / 原种 / 种子 / 种植用 / 盆栽 / 苗
```

4. 不命中明确外地来源：

```text
潍坊 / 徐州 / 临沂 / 内蒙古 / 甘肃 / 云南 / 贵州 / 河北 / 东北 / 日本进口 / 丰沛县
```

其中 `山姆` 不作为外地来源剔除。当前批次中用户已人工查看详情页，确认相关山姆商品实际关联滕州马铃薯，所以只要标题短缺信息，进入 `review_sample` 复核，不直接剔除。

5. 不命中明显无关商品词：

```text
烧饼 / 锅饼 / 菜煎饼 / 辣子鸡 / 辣椒 / 石榴汁 / 煎饼 / 白粥 / 糊涂面 / 面粉 / 盐豆子 / 糁汤 / 花生 / 芝麻 / 大席菜 / 小鱼 / 芥菜 / 疙瘩 / 烙馍 / 烙饼 / 方便面 / 大豆 / 黄豆 / 丸子 / 香椿 / 窝头 / 饮料 / 山楂 / 橙子 / 柠檬 / 挎包
```

判断公式：

```text
is_relevant_title =
  has_required_product
  and has_required_local_geo
  and not is_seed_or_growing_material
  and not has_other_origin
  and not is_noise_or_unrelated_product
```

#### 加工/非鲜薯形态

当前滕州马铃薯规则不剔除加工零食或非鲜薯形态。以下词命中后保留为马铃薯产品信号，但标记：

```text
is_processed_or_prepared_food = 1
product_form = prepared
```

关键词包括：

```text
土豆丝 / 土豆片 / 薯片 / 薯条 / 土豆粉 / 淀粉 / 粉条 / 火锅粉
```

如果这些标题同时命中 `滕州/枣庄`，进入 `analysis_sample`；如果只命中 `山东` 而不命中 `滕州/枣庄`，进入 `review_sample`。

#### 复核样本

以下两类不进入正式 `analysis_sample`，但进入 `pinduoduo_review_sample.csv`：

1. 标题有 `山东 + 土豆/马铃薯`，但没有 `滕州/枣庄`：

```text
山东现挖小土豆新鲜黄皮
山东土豆黄皮黄心批发价
新土豆山东新鲜现挖黄皮
【整整一箱】山东黄皮土
【沙地土豆】山东头茬新
```

这类记录使用：

```text
exclude_reason = missing_required_local_geo_keyword
origin_confidence = review_needed
```

2. 标题过短或被促销标识截断，但有滕州/枣庄/山东或鲜薯特征：

```text
山东滕州正宗新鲜
2026山东滕州直发沙地精
山姆超市新鲜种植黄心新
正宗山东迷你超粉
```

这类记录使用：

```text
exclude_reason = title_too_short_or_truncated
origin_confidence = review_needed
```

#### 诊断字段

```text
has_malingshu
has_tudou
has_xiaotudou
has_potato_variant_signal
has_required_product
has_tengzhou
has_zaozhuang
has_shandong
has_required_local_geo
has_fresh_potato_signal
is_processed_or_prepared_food
product_form
is_seed_or_growing_material
has_other_origin
is_noise_or_unrelated_product
is_title_truncated
origin_confidence
is_relevant_title
```

`origin_confidence` 当前取值：

```text
title_strong
review_needed
excluded
```

#### 排除原因

滕州马铃薯当前使用这些 `exclude_reason`：

```text
seed_or_growing_material
other_origin
noise_or_unrelated_product
title_too_short_or_truncated
missing_required_local_geo_keyword
missing_required_product_keyword
duplicate
```

优先级为：

1. 种薯、土豆种、原种、种子等种植材料。
2. 明确外地来源。
3. 明显无关商品。
4. 标题过短或被促销标识截断，但有复核价值。
5. 有土豆/马铃薯产品信号，但缺少滕州/枣庄本地强地域信号。
6. 缺少马铃薯/土豆产品信号。
7. 标题和价格近似去重后的重复记录。

#### 当前输出口径

当前批次 `pinduoduo_listings_raw.csv` 共 172 行，清洗后：

```text
full=172
analysis=19
exclusion=153
review=36
```

分析样本当前全部为 `product_form = fresh`。复核样本中：

```text
missing_required_local_geo_keyword    22
title_too_short_or_truncated          14
```

剔除原因分布：

```text
noise_or_unrelated_product            51
missing_required_local_geo_keyword    40
title_too_short_or_truncated          19
duplicate                             15
missing_required_product_keyword      15
other_origin                          11
seed_or_growing_material               2
```

典型保留：

```text
滕州黄皮土豆蒸煮烤炖吃
2026新大土豆山东滕州直
山东滕州现挖新土豆黄皮
山东滕州农家小土豆马铃
滕州特产马铃薯土豆迷你
山东滕州黄皮黄心土豆洋
```

典型复核：

```text
山东现挖小土豆新鲜黄皮
山东土豆黄皮黄心批发价
新土豆山东新鲜现挖黄皮
山姆超市新鲜种植黄心新
2026山东滕州直发沙地精
```

典型排除：

```text
山东枣庄老面烧饼特产传
山东枣庄辣子鸡特产滕州
山东潍坊土豆 新鲜黄心马
徐州丰沛县特产老粥大豆
滕州马铃薯种薯土豆种子
```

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
