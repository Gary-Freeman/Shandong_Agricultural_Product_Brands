from scripts.pinduoduo._xml_parser import (
    TextNode,
    extract_listing_cards,
    extract_text_nodes,
    parse_bounds,
    text_nodes_to_records,
)


SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="综合" resource-id="com.xunmeng.pinduoduo:id/title" class="android.widget.TextView" bounds="[28,130][76,200]" />
  <node index="2" text="五星好店" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[30,211][118,260]" />
  <node index="3" text="【新鲜山东净大葱】山东新鲜大葱" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,820][523,849]" />
  <node index="4" text="10万+人下单后3天内收到货" resource-id="" class="android.widget.TextView" bounds="[14,859][276,884]" />
  <node index="5" text="先用后付" resource-id="" class="android.widget.TextView" bounds="[283,859][394,884]" />
  <node index="6" text="限购1件" resource-id="" class="android.widget.TextView" bounds="[401,859][490,884]" />
  <node index="7" text="¥" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,904][29,928]" />
  <node index="8" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,894][48,931]" />
  <node index="9" text="全店总售394万+件" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[82,898][280,927]" />
  <node index="10" text="【叶葱】山东铁杆精品大葱章丘新鲜蔬菜" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,820][1066,849]" />
  <node index="11" text="1.5万人下单后2天内收到货" resource-id="" class="android.widget.TextView" bounds="[557,859][813,884]" />
  <node index="12" text="坏了包赔" resource-id="" class="android.widget.TextView" bounds="[938,859][1022,884]" />
  <node index="13" text="券后" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[557,902][599,926]" />
  <node index="14" text="¥" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[603,904][616,928]" />
  <node index="15" text="5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[618,894][656,931]" />
  <node index="16" text="全店总售128万+件" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[661,898][858,927]" />
</node></hierarchy>
"""


PRICE_FORMS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="商品A" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,320][523,349]" />
  <node index="2" text="¥7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,374][90,410]" />
  <node index="3" text="商品B" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,320][1066,349]" />
  <node index="4" text="券后价¥5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[557,374][730,410]" />
  <node index="5" text="商品C" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,620][523,649]" />
  <node index="6" text="限1件¥5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,674][190,710]" />
  <node index="7" text="商品D" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,620][1066,649]" />
  <node index="8" text="券后" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[557,674][599,702]" />
  <node index="9" text="¥" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[603,676][616,700]" />
  <node index="10" text="5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[618,666][656,703]" />
</node></hierarchy>
"""


def test_parse_bounds_returns_coordinates():
    assert parse_bounds("[14,820][523,849]") == (14, 820, 523, 849)


def test_extract_text_nodes_returns_text_and_geometry():
    nodes = extract_text_nodes(SAMPLE_XML)

    assert len(nodes) == 16
    first = nodes[0]
    assert first.text == "综合"
    assert first.class_name == "android.widget.TextView"
    assert first.resource_id == "com.xunmeng.pinduoduo:id/title"
    assert first.bounds == "[28,130][76,200]"
    assert (first.left, first.top, first.right, first.bottom) == (28, 130, 76, 200)


def test_extract_listing_cards_groups_two_products_and_filters_top_bar():
    nodes = extract_text_nodes(SAMPLE_XML)
    cards = extract_listing_cards(
        nodes,
        brand_slug="shandong",
        search_keyword="大葱",
        session_id="session-1",
        screen_index=3,
        screenshot_path="/tmp/screenshot.png",
        xml_path="/tmp/sample.xml",
        capture_time="2026-04-16T10:00:00+08:00",
    )

    assert len(cards) == 2
    assert [card["raw_title"] for card in cards] == [
        "【新鲜山东净大葱】山东新鲜大葱",
        "【叶葱】山东铁杆精品大葱章丘新鲜蔬菜",
    ]
    assert [card["raw_price_text"] for card in cards] == ["¥ 7", "券后 ¥ 5.9"]
    assert [card["raw_heat_text"] for card in cards] == [
        "10万+人下单后3天内收到货 | 全店总售394万+件",
        "1.5万人下单后2天内收到货 | 全店总售128万+件",
    ]
    assert [card["raw_service_text"] for card in cards] == ["先用后付 | 限购1件", "坏了包赔"]
    assert [card["card_index"] for card in cards] == [1, 2]
    assert cards[0]["title_bounds"] == "[14,820][523,849]"
    assert cards[1]["title_bounds"] == "[557,820][1066,849]"
    assert cards[0]["card_bounds"] == "[14,820][523,931]"
    assert cards[1]["card_bounds"] == "[557,820][1066,931]"
    assert all(card["parser_version"] == "pdd_listing_xml_v1" for card in cards)
    assert all(card["brand_slug"] == "shandong" for card in cards)
    assert all(card["search_keyword"] == "大葱" for card in cards)
    assert all(card["session_id"] == "session-1" for card in cards)
    assert all(card["screen_index"] == 3 for card in cards)
    assert all(card["screenshot_path"] == "/tmp/screenshot.png" for card in cards)
    assert all(card["xml_path"] == "/tmp/sample.xml" for card in cards)
    assert all(card["ocr_path"] == "" for card in cards)
    assert all(card["capture_time"] == "2026-04-16T10:00:00+08:00" for card in cards)
    assert all("综合" not in card["source_text"] for card in cards)
    assert all("五星好店" not in card["source_text"] for card in cards)


def test_extract_listing_cards_handles_price_forms_with_and_without_separators():
    nodes = extract_text_nodes(PRICE_FORMS_XML)
    cards = extract_listing_cards(
        nodes,
        brand_slug="shandong",
        search_keyword="大葱",
        session_id="session-2",
        screen_index=4,
        screenshot_path="/tmp/screenshot-2.png",
        xml_path="/tmp/price-forms.xml",
        capture_time="2026-04-16T11:00:00+08:00",
    )

    assert [card["raw_title"] for card in cards] == ["商品A", "商品B", "商品C", "商品D"]
    assert [card["raw_price_text"] for card in cards] == [
        "¥ 7",
        "券后价 ¥ 5.9",
        "限1件 ¥ 5.9",
        "券后 ¥ 5.9",
    ]


def test_text_nodes_to_records_exports_center_x():
    node = TextNode(
        text="商品",
        class_name="android.widget.TextView",
        resource_id="com.xunmeng.pinduoduo:id/tv_title",
        bounds="[10,20][30,40]",
        left=10,
        top=20,
        right=30,
        bottom=40,
    )

    records = text_nodes_to_records([node])
    assert records[0]["center_x"] == 20.0
