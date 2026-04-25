import os
import re
import shutil

# ====================== 【只需修改这里的参数】 ======================
# 1. 截图存放的文件夹路径（Windows用/或者\\分隔）
SCREENSHOT_FOLDER = r"D:\QQ下载\Screenshot_20260422_202005_com.taobao.taobao等80项文件"
# 2. 重命名后的文件保存位置（建议和原图同文件夹，也可改其他路径）
NEW_FOLDER = r"D:\章丘大葱"  # 自动创建，无需手动建
# ==================================================================

# 支持的图片格式
IMAGE_FORMATS = (".png", ".jpg", ".jpeg", ".bmp", ".tiff")

def extract_time_from_filename(filename):
    """从截图文件名中提取时间戳（核心：按这个排序）"""
    # 匹配文件名中的数字时间串（比如 20260422_202005 这类格式）
    time_pattern = re.compile(r'(\d{6,14})')  # 匹配6位以上数字（时间戳）
    match = time_pattern.search(filename)
    if match:
        return int(match.group(1))  # 转为数字方便排序
    return 0  # 无时间戳的文件排最后

def is_renamed_file(filename):
    """判断文件是否已经按规则命名（避免重复处理）"""
    pattern = r"^\d{2}_(detail|comment)_01\.[a-zA-Z0-9]+$"
    return re.match(pattern, filename) is not None

def get_new_files_by_filename_time():
    """获取未命名的新图片，按【文件名中的时间戳】升序排序（最早的在前）"""
    all_files = os.listdir(SCREENSHOT_FOLDER)
    new_files = []
    
    for f in all_files:
        # 跳过已命名的文件 + 只保留图片格式
        if not is_renamed_file(f) and f.lower().endswith(IMAGE_FORMATS):
            time_stamp = extract_time_from_filename(f)
            new_files.append((time_stamp, f))
    
    # 按文件名中的时间戳升序排序（核心：最早的截图在前）
    new_files.sort(key=lambda x: x[0])
    # 只返回文件名列表
    return [f[1] for f in new_files]

def get_next_group_number():
    """获取下一个可用的组序号（比如已有01、02组，下一个就是03）"""
    # 检查重命名后的文件夹
    if not os.path.exists(NEW_FOLDER):
        return 1
    
    all_files = os.listdir(NEW_FOLDER)
    group_numbers = []
    
    for f in all_files:
        if is_renamed_file(f):
            # 提取组序号（比如从01_detail_01.jpg中提取01）
            group_num = f[:2]
            if group_num.isdigit():
                group_numbers.append(int(group_num))
    
    if not group_numbers:
        return 1  # 没有已命名文件，从第1组开始
    return max(group_numbers) + 1  # 续接已有组序号

def rename_screenshots_keep_original():
    # 检查原图文件夹是否存在
    if not os.path.isdir(SCREENSHOT_FOLDER):
        print(f"❌ 错误：原图文件夹不存在，请检查路径：{SCREENSHOT_FOLDER}")
        return
    
    # 创建重命名后的文件夹（不存在则自动创建）
    os.makedirs(NEW_FOLDER, exist_ok=True)

    # 获取未命名的新图片（按文件名时间戳排序）
    new_image_files = get_new_files_by_filename_time()
    
    if not new_image_files:
        print("✅ 未找到需要命名的新图片！")
        return
    
    # 检查新图片数量是否为2的倍数（每组必须是detail+comment各1张）
    if len(new_image_files) % 2 != 0:
        print(f"❌ 错误：新截图数量为 {len(new_image_files)} 张，必须是2的倍数（每组1张detail+1张comment）！")
        return
    
    # 获取下一个组序号
    start_group = get_next_group_number()
    # 计算总组数
    total_groups = len(new_image_files) // 2
    
    # 提示信息
    print(f"✅ 已找到 {len(new_image_files)} 张新截图 → 可分为 {total_groups} 组（从第{start_group}组开始）")
    print(f"📌 重命名后的文件会保存到：{NEW_FOLDER}（原图保留，不修改）")
    confirm = input("\n确认开始重命名？(输入 y 确认，其他键取消)：")
    if confirm.lower() != "y":
        print("🚫 操作已取消！")
        return

    # 开始按组命名（复制重命名，保留原图）
    print(f"\n✅ 开始按组命名（保留原图）...")
    success_count = 0

    for group_idx in range(total_groups):
        # 当前组序号（补两位，1→01、2→02）
        current_group = start_group + group_idx
        group_num_str = f"{current_group:02d}"
        
        # 每组的第1张=detail，第2张=comment（按时间戳排序）
        detail_file = new_image_files[group_idx * 2]
        comment_file = new_image_files[group_idx * 2 + 1]
        
        # 处理detail文件（复制+重命名，不修改原图）
        detail_ext = os.path.splitext(detail_file)[1]
        detail_new_name = f"{group_num_str}_detail_01{detail_ext}"
        detail_old_path = os.path.join(SCREENSHOT_FOLDER, detail_file)
        detail_new_path = os.path.join(NEW_FOLDER, detail_new_name)
        shutil.copy2(detail_old_path, detail_new_path)  # 复制保留原图
        print(f"✅ 第{current_group}组-detail：{detail_file}  →  {detail_new_name}（已复制，原图保留）")
        success_count += 1
        
        # 处理comment文件（复制+重命名，不修改原图）
        comment_ext = os.path.splitext(comment_file)[1]
        comment_new_name = f"{group_num_str}_comment_01{comment_ext}"
        comment_old_path = os.path.join(SCREENSHOT_FOLDER, comment_file)
        comment_new_path = os.path.join(NEW_FOLDER, comment_new_name)
        shutil.copy2(comment_old_path, comment_new_path)  # 复制保留原图
        print(f"✅ 第{current_group}组-comment：{comment_file}  →  {comment_new_name}（已复制，原图保留）")
        success_count += 1

    print(f"\n🎉 操作完成！")
    print(f"📊 共成功复制并重命名 {success_count} 张截图")
    print(f"📁 重命名后的文件位置：{NEW_FOLDER}")
    print(f"🔒 原图位置：{SCREENSHOT_FOLDER}（未修改、未删除）")

if __name__ == "__main__":
    rename_screenshots_keep_original()
