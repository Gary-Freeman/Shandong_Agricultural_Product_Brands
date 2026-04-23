"""Legacy reference only.

Superseded by scripts/taobao/02_clean_zhangqiu_dacong_listings.py.
Keep this file as a historical reference for the original Zhangqiu Dacong
cleaning rules; do not use it as the active pipeline entrypoint.
"""

import re
from pathlib import Path
import pandas as pd

SEED_RELATED_PATTERN = re.compile(
    r"种子|种籽|葱籽|葱种|葱苗|苗秧|秧苗|葱秧|根苗|带根|葱栽子|栽子|葱根"
)
OTHER_SCALLION_TYPE_PATTERN = re.compile(r"鸡腿葱|羊角葱|毛葱|沙葱")


def read_csv_auto(path: str | Path) -> pd.DataFrame:
    path = Path(path)

    if not path.exists():
        raise FileNotFoundError(f"文件不存在：{path}")

    last_error = None
    for enc in ["utf-8-sig", "utf-8", "gb18030", "gbk"]:
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError as e:
            last_error = e
            continue
        except Exception as e:
            raise RuntimeError(f"读取 CSV 失败，非编码问题：{e}") from e
    raise ValueError(f"CSV 编码无法识别：{path}\n最后一个解码错误：{last_error}")


def clean_text(x) -> str:
    if pd.isna(x):
        return ""
    x = str(x).replace("\u3000", " ").replace("\xa0", " ")
    x = re.sub(r"\s+", " ", x).strip()
    return x


def normalize_item_id(item_id, item_url) -> str:
    """
    优先使用“商品id”，如果为空，则尝试从“商品链接”中解析 id=123456789
    """
    # 先处理商品id
    if pd.notna(item_id):
        s = str(item_id).strip()
        if s and s.lower() != "nan":
            # 处理 4621401711080.0 这种情况
            if re.fullmatch(r"\d+\.0", s):
                s = s[:-2]
            return s

    # 再从商品链接里提取
    url = clean_text(item_url)
    m = re.search(r"[?&]id=(\d+)", url)
    if m:
        return m.group(1)

    return ""


def sales_num_processed(payment_text: str):
    """
    处理规则：
    1) 精确值：x人付款 -> 直接返回 x
    2) 非精确值：x+人付款
       - x <= 100         -> x
       - 100 < x <= 1000  -> x + 50
       - 1000 < x <=10000 -> x + 100
       - 其他             -> x
    3) 万级展示：y万人付款 / y万+人付款
       - 按展示精度取区间中位数
       - 1万人付款 -> 15000
       - 1.2万人付款 -> 12500
       - 1.23万人付款 -> 12350
    """
    s = clean_text(payment_text)
    if not s:
        return None

    # 先匹配万级：1万+人付款 / 1.2万人付款
    m_wan = re.search(r"(\d+(?:\.\d+)?)\s*万\+?人付款", s)
    if m_wan:
        y_str = m_wan.group(1)
        if "." in y_str:
            integer_part, decimal_part = y_str.split(".", 1)
            decimal_places = len(decimal_part)
            step = 10 ** max(0, 4 - decimal_places)
            base = int(integer_part) * 10000 + int(decimal_part) * step
            return base + step // 2
        y = int(y_str)
        return y * 10000 + 5000

    # 再匹配带 + 的非精确值：356+人付款
    m_plus = re.search(r"(\d+)\+人付款", s)
    if m_plus:
        x = int(m_plus.group(1))
        if x <= 100:
            return x
        elif x <= 1000:
            return x + 50
        elif x <= 10000:
            return x + 100
        else:
            return x

    # 最后匹配精确值：356人付款
    m_exact = re.search(r"(\d+)人付款", s)
    if m_exact:
        return int(m_exact.group(1))

    return None

def is_exact_payment_text(payment_text: str):
    s = clean_text(payment_text)
    if re.search(r"\d+\+人付款", s):
        return 0
    if re.search(r"\d+(?:\.\d+)?万\+?人付款", s):
        return 0
    if re.search(r"\d+人付款", s):
        return 1
    return None


def has_keyword_pattern(text: str, pattern: re.Pattern) -> int:
    return 1 if pattern.search(text) else 0


def write_csv_strict(df: pd.DataFrame, path: Path) -> Path:
    try:
        df.to_csv(path, index=False, encoding="utf-8-sig")
        return path
    except PermissionError as e:
        raise PermissionError(
            f"无法覆盖写入文件：{path}\n请先关闭正在占用该 CSV 的 Excel/WPS/编辑器，然后重新运行脚本。"
        ) from e

def main():
    base_dir = Path(__file__).resolve().parent
    input_path = base_dir / "taobao_listings_raw.csv"
    outdir = base_dir / "taobao_clean_output"
    outdir.mkdir(parents=True, exist_ok=True)

    df = read_csv_auto(input_path).copy()

    # 只处理这份 CSV 的真实列名
    expected_cols = [
        "关键词", "店铺名称", "店铺链接", "地理位置", "产品名称", "产品价格",
        "付款人数", "图片地址", "商品链接", "商品id", "当前页面网址", "当前时间", "页码"
    ]
    for col in expected_cols:
        if col not in df.columns:
            df[col] = ""

    # 基础文本清洗
    text_cols = ["关键词", "店铺名称", "店铺链接", "地理位置", "产品名称", "产品价格",
                 "付款人数", "图片地址", "商品链接", "当前页面网址", "当前时间"]
    for col in text_cols:
        df[col] = df[col].apply(clean_text)

    # 删除标题为空的记录
    df = df[df["产品名称"] != ""].copy()

    # 构造标准化商品键，用于去重
    df["item_key"] = df.apply(
        lambda row: normalize_item_id(row.get("商品id"), row.get("商品链接")),
        axis=1
    )

    # 如果 item_key 为空，就用标题+店铺+价格兜底
    df["fallback_key"] = (
        df["产品名称"].fillna("") + "||" +
        df["店铺名称"].fillna("") + "||" +
        df["产品价格"].fillna("")
    )

    # 先按 item_key 去重，再对没有 item_key 的按 fallback_key 去重
    has_item_key = df["item_key"] != ""
    df_with_id = df[has_item_key].drop_duplicates(subset=["item_key"], keep="first").copy()
    df_no_id = df[~has_item_key].drop_duplicates(subset=["fallback_key"], keep="first").copy()
    df = pd.concat([df_with_id, df_no_id], ignore_index=True)

    # 价格数值化（可选，后面分析方便）
    df["price_num"] = (
        df["产品价格"]
        .str.replace("¥", "", regex=False)
        .str.replace(",", "", regex=False)
    )
    df["price_num"] = pd.to_numeric(df["price_num"], errors="coerce")

    # 付款人数 -> 估算销量
    df["sales_num_processed"] = df["付款人数"].apply(sales_num_processed)

    # 标题标签
    df["has_zhangqiu"] = df["产品名称"].apply(lambda x: 1 if "章丘" in x else 0)
    df["has_dacong"] = df["产品名称"].apply(lambda x: 1 if "大葱" in x else 0)
    df["contains_exact_phrase"] = df["产品名称"].apply(lambda x: 1 if "章丘大葱" in x else 0)
    df["is_relevant_title"] = ((df["has_zhangqiu"] == 1) & (df["has_dacong"] == 1)).astype(int)

    # 非鲜葱本体的标题先做标签，不直接删，后面分析时再决定怎么用
    df["is_seed"] = df["产品名称"].apply(lambda x: has_keyword_pattern(x, SEED_RELATED_PATTERN))
    df["is_other_scallion_type"] = df["产品名称"].apply(
        lambda x: has_keyword_pattern(x, OTHER_SCALLION_TYPE_PATTERN)
    )

    # 这一步的正式筛选条件：与（AND）
    df["sales_gt_10"] = df["sales_num_processed"].apply(lambda x: 1 if pd.notna(x) and x > 10 else 0)

    analysis_df = df[
        (df["sales_gt_10"] == 1) &
        (df["is_relevant_title"] == 1)
    ].copy()

    # 排序方便查看
    df = df.sort_values(by=["sales_num_processed", "price_num"], ascending=[False, True])
    analysis_df = analysis_df.sort_values(by=["sales_num_processed", "price_num"], ascending=[False, True])

    # 输出
    full_path = outdir / "taobao_cleaned_full.csv"
    sample_path = outdir / "taobao_analysis_sample.csv"

    full_written_path = write_csv_strict(df, full_path)
    sample_written_path = write_csv_strict(analysis_df, sample_path)

    # 打印摘要
    print("清洗完成。")
    print(f"原始记录数：{len(read_csv_auto(input_path))}")
    print(f"去重后记录数：{len(df)}")
    print(f"满足“销量>10 且 标题同时包含章丘和大葱”的样本数：{len(analysis_df)}")
    print("\n标题相关性标记分布：")
    print(df["is_relevant_title"].value_counts(dropna=False))
    print("\n种子标签分布：")
    print(df["is_seed"].value_counts(dropna=False))
    print("\n其他葱型标签分布：")
    print(df["is_other_scallion_type"].value_counts(dropna=False))
    print("\n输出文件：")
    print(full_written_path)
    print(sample_written_path)


if __name__ == "__main__":
    main()
