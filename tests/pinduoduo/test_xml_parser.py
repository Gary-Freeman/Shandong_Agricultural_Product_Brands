from __future__ import annotations

from scripts.pinduoduo._xml_parser import (
    TextNode,
    extract_listing_cards,
    extract_text_nodes,
    parse_bounds,
    text_nodes_to_records,
)


SAMPLE_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="\u7efc\u5408" resource-id="com.xunmeng.pinduoduo:id/title" class="android.widget.TextView" bounds="[28,130][76,200]" />
  <node index="2" text="\u4e94\u661f\u597d\u5e97" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[30,211][118,260]" />
  <node index="3" text="\u3010\u65b0\u9c9c\u5c71\u4e1c\u5927\u8471\u3011\u5c71\u4e1c\u65b0\u9c9c\u5927\u8471" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,820][523,849]" />
  <node index="4" text="10\u4e07+\u4eba\u4e0b\u5355\u540e3\u5929\u5185\u6536\u5230\u8d27" resource-id="" class="android.widget.TextView" bounds="[14,859][276,884]" />
  <node index="5" text="\u5148\u7528\u540e\u4ed8" resource-id="" class="android.widget.TextView" bounds="[283,859][394,884]" />
  <node index="6" text="\u9650\u8d2d" resource-id="" class="android.widget.TextView" bounds="[401,859][470,884]" />
  <node index="7" text="\u96501\u4ef6" resource-id="" class="android.widget.TextView" bounds="[476,859][556,884]" />
  <node index="8" text="\u7acb\u51cf" resource-id="" class="android.widget.TextView" bounds="[560,859][630,884]" />
  <node index="9" text="\u00a5" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,904][29,928]" />
  <node index="10" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,894][48,931]" />
  <node index="11" text="\u5168\u5e97\u603b\u552e394\u4e07+\u4ef6" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[82,898][280,927]" />
  <node index="12" text="\u3010\u53f6\u8471\u751f\u6001\u8349\u672c\u3011\u5c71\u4e1c\u53f6\u8471" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,820][1066,849]" />
  <node index="13" text="1.5\u4e07\u4eba\u4e0b\u5355\u540e2\u5929\u5185\u6536\u5230\u8d27" resource-id="" class="android.widget.TextView" bounds="[557,859][813,884]" />
  <node index="14" text="\u5df2\u62fc" resource-id="" class="android.widget.TextView" bounds="[818,859][882,884]" />
  <node index="15" text="\u5df2\u62a2" resource-id="" class="android.widget.TextView" bounds="[888,859][952,884]" />
  <node index="16" text="\u574f\u4e86\u5305\u8d54" resource-id="" class="android.widget.TextView" bounds="[938,859][1022,884]" />
  <node index="17" text="\u5238\u540e" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[557,902][599,926]" />
  <node index="18" text="\u00a5" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[603,904][616,928]" />
  <node index="19" text="5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[618,894][656,931]" />
  <node index="20" text="\u5168\u5e97\u603b\u552e128\u4e07+\u4ef6" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[661,898][858,927]" />
</node></hierarchy>
"""


PRICE_FORMS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="\u5546\u54c1A" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,320][523,349]" />
  <node index="2" text="\u00a5" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,374][29,410]" />
  <node index="3" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,374][90,410]" />
  <node index="4" text="\u5546\u54c1B" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,320][1066,349]" />
  <node index="5" text="\u5238\u540e" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[557,374][599,410]" />
  <node index="6" text="\u00a5" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[603,374][616,410]" />
  <node index="7" text="5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[618,374][680,410]" />
  <node index="8" text="\u5546\u54c1C" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,620][523,649]" />
  <node index="9" text="\u00a5\u0037" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,674][90,710]" />
  <node index="10" text="\u5546\u54c1D" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,620][1066,649]" />
  <node index="11" text="\u5238\u540e\u4ef7\u00a5\u0035.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[557,674][730,710]" />
  <node index="12" text="\u5546\u54c1E" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,920][523,949]" />
  <node index="13" text="\u96501\u4ef6\u00a5\u0035.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,974][190,1010]" />
</node></hierarchy>
"""


def test_parse_bounds_returns_coordinates():
    assert parse_bounds("[14,820][523,849]") == (14, 820, 523, 849)


def test_parse_bounds_rejects_invalid_input():
    try:
        parse_bounds("not-a-bounds-string")
    except ValueError as exc:
        assert "Invalid bounds" in str(exc)
    else:
        raise AssertionError("parse_bounds() should reject invalid bounds")


def test_extract_text_nodes_returns_text_and_geometry():
    nodes = extract_text_nodes(SAMPLE_XML)

    assert len(nodes) == 20
    first = nodes[0]
    assert first.text == "\u7efc\u5408"
    assert first.class_name == "android.widget.TextView"
    assert first.resource_id == "com.xunmeng.pinduoduo:id/title"
    assert first.bounds == "[28,130][76,200]"
    assert (first.left, first.top, first.right, first.bottom) == (28, 130, 76, 200)


def test_extract_listing_cards_groups_two_products_and_filters_top_bar():
    nodes = extract_text_nodes(SAMPLE_XML)
    cards = extract_listing_cards(
        nodes,
        brand_slug="shandong",
        search_keyword="\u5927\u8471",
        session_id="session-1",
        screen_index=3,
        screenshot_path="/tmp/screenshot.png",
        xml_path="/tmp/sample.xml",
        capture_time="2026-04-16T10:00:00+08:00",
    )

    assert len(cards) == 2
    assert [card["raw_title"] for card in cards] == [
        "\u3010\u65b0\u9c9c\u5c71\u4e1c\u5927\u8471\u3011\u5c71\u4e1c\u65b0\u9c9c\u5927\u8471",
        "\u3010\u53f6\u8471\u751f\u6001\u8349\u672c\u3011\u5c71\u4e1c\u53f6\u8471",
    ]
    assert [card["raw_price_text"] for card in cards] == ["\u00a5 7", "\u5238\u540e \u00a5 5.9"]
    assert [card["raw_heat_text"] for card in cards] == [
        "10\u4e07+\u4eba\u4e0b\u5355\u540e3\u5929\u5185\u6536\u5230\u8d27 | \u5168\u5e97\u603b\u552e394\u4e07+\u4ef6",
        "1.5\u4e07\u4eba\u4e0b\u5355\u540e2\u5929\u5185\u6536\u5230\u8d27 | \u5df2\u62fc | \u5df2\u62a2 | \u5168\u5e97\u603b\u552e128\u4e07+\u4ef6",
    ]
    assert [card["raw_service_text"] for card in cards] == [
        "\u5148\u7528\u540e\u4ed8 | \u9650\u8d2d | \u96501\u4ef6",
        "\u7acb\u51cf | \u574f\u4e86\u5305\u8d54",
    ]
    assert [card["card_index"] for card in cards] == [1, 2]
    assert cards[0]["title_bounds"] == "[14,820][523,849]"
    assert cards[1]["title_bounds"] == "[557,820][1066,849]"
    assert cards[0]["card_bounds"] == "[14,820][556,931]"
    assert cards[1]["card_bounds"] == "[557,820][1066,931]"
    assert all(card["parser_version"] == "pdd_listing_xml_v1" for card in cards)
    assert all(card["brand_slug"] == "shandong" for card in cards)
    assert all(card["search_keyword"] == "\u5927\u8471" for card in cards)
    assert all(card["session_id"] == "session-1" for card in cards)
    assert all(card["screen_index"] == 3 for card in cards)
    assert all(card["screenshot_path"] == "/tmp/screenshot.png" for card in cards)
    assert all(card["xml_path"] == "/tmp/sample.xml" for card in cards)
    assert all(card["ocr_path"] == "" for card in cards)
    assert all(card["capture_time"] == "2026-04-16T10:00:00+08:00" for card in cards)
    assert all("\u7efc\u5408" not in card["source_text"] for card in cards)
    assert all("\u4e94\u661f\u597d\u5e97" not in card["source_text"] for card in cards)


def test_extract_listing_cards_keeps_title_above_old_threshold():
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="\u9876\u90e8\u5546\u54c1" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,250][523,279]" />
  <node index="2" text="\u00a5" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,290][29,314]" />
  <node index="3" text="7" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[31,290][48,314]" />
</node></hierarchy>
"""

    cards = extract_listing_cards(
        extract_text_nodes(xml_text),
        brand_slug="shandong",
        search_keyword="\u5927\u8471",
        session_id="session-3",
        screen_index=5,
        screenshot_path="/tmp/screenshot-3.png",
        xml_path="/tmp/top-title.xml",
        capture_time="2026-04-16T12:00:00+08:00",
    )

    assert len(cards) == 1
    assert cards[0]["raw_title"] == "\u9876\u90e8\u5546\u54c1"


def test_extract_listing_cards_handles_price_forms_with_and_without_separators():
    nodes = extract_text_nodes(PRICE_FORMS_XML)
    cards = extract_listing_cards(
        nodes,
        brand_slug="shandong",
        search_keyword="\u5927\u8471",
        session_id="session-2",
        screen_index=4,
        screenshot_path="/tmp/screenshot-2.png",
        xml_path="/tmp/price-forms.xml",
        capture_time="2026-04-16T11:00:00+08:00",
    )

    assert [card["raw_title"] for card in cards] == [
        "\u5546\u54c1A",
        "\u5546\u54c1B",
        "\u5546\u54c1C",
        "\u5546\u54c1D",
        "\u5546\u54c1E",
    ]
    assert [card["raw_price_text"] for card in cards] == [
        "\u00a5 7",
        "\u5238\u540e \u00a5 5.9",
        "\u00a5 7",
        "\u5238\u540e\u4ef7 \u00a5 5.9",
        "\u96501\u4ef6 \u00a5 5.9",
    ]


def test_extract_listing_cards_keeps_service_words_inside_price_nodes():
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="\u6df7\u5408\u5546\u54c1A" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,620][523,649]" />
  <node index="2" text="\u96501\u4ef6\u00a5\u0035.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,674][190,710]" />
  <node index="3" text="\u6df7\u5408\u5546\u54c1B" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[557,620][1066,649]" />
  <node index="4" text="\u7acb\u51cf\u00a5\u0033" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[560,674][670,710]" />
</node></hierarchy>
"""

    cards = extract_listing_cards(
        extract_text_nodes(xml_text),
        brand_slug="shandong",
        search_keyword="\u5927\u8471",
        session_id="session-4",
        screen_index=6,
        screenshot_path="/tmp/screenshot-4.png",
        xml_path="/tmp/mixed-node.xml",
        capture_time="2026-04-16T13:00:00+08:00",
    )

    assert [card["raw_price_text"] for card in cards] == ["\u96501\u4ef6 \u00a5 5.9", "\u00a5 3"]
    assert [card["raw_service_text"] for card in cards] == ["\u96501\u4ef6", "\u7acb\u51cf"]


def test_extract_listing_cards_supports_coupon_price_without_currency_symbol():
    xml_text = """<?xml version="1.0" encoding="UTF-8"?>
<hierarchy rotation="0"><node index="0" text="" resource-id="" class="android.widget.FrameLayout" bounds="[0,0][1080,1920]">
  <node index="1" text="\u5238\u540e\u5546\u54c1" resource-id="com.xunmeng.pinduoduo:id/tv_title" class="android.widget.TextView" bounds="[14,620][523,649]" />
  <node index="2" text="\u5238\u540e5.9" resource-id="com.xunmeng.pinduoduo:id/pdd" class="android.widget.TextView" bounds="[16,674][190,710]" />
</node></hierarchy>
"""

    cards = extract_listing_cards(
        extract_text_nodes(xml_text),
        brand_slug="shandong",
        search_keyword="\u5927\u8471",
        session_id="session-5",
        screen_index=7,
        screenshot_path="/tmp/screenshot-5.png",
        xml_path="/tmp/coupon-price.xml",
        capture_time="2026-04-16T14:00:00+08:00",
    )

    assert [card["raw_price_text"] for card in cards] == ["\u5238\u540e 5.9"]


def test_text_nodes_to_records_exports_center_x():
    node = TextNode(
        text="\u5546\u54c1",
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
