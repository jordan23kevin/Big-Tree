import os
import json
import hashlib
import glob
from datetime import datetime

SRC = r"D:\Semems\2印花\ai\Lovart\raw"
TRACK = os.path.join(r"D:\Semems\2印花\ai\Lovart", ".meitu_track.json")

EXPORT_TXT = True   # 是否导出未处理列表
SHOW_TOP = 10       # 显示前多少个未处理文件


def md5(file_path):
    with open(file_path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def main():
    print("📋 Meitu 去背状态检查\n")

    # === 读取 track ===
    if not os.path.exists(TRACK):
        print("⚠️ 未找到 .meitu_track.json（所有图片都会被当作未处理）")
        processed = set()
    else:
        try:
            data = json.load(open(TRACK, "r", encoding="utf-8"))
            processed = set(data.get("processed_source_md5", []))
        except Exception as e:
            print(f"❌ track 文件损坏: {e}")
            return

    # === 扫描图片 ===
    images = sorted(glob.glob(os.path.join(SRC, "*.png")))

    new_files = []
    dup_map = {}  # md5 -> 文件列表

    for img in images:
        h = md5(img)

        # 记录重复内容
        dup_map.setdefault(h, []).append(os.path.basename(img))

        if h not in processed:
            new_files.append(os.path.basename(img))

    # === 输出统计 ===
    print(f"📦 总图片数: {len(images)}")
    print(f"✅ 已处理: {len(processed)}（按 md5）")
    print(f"🆕 待处理: {len(new_files)}")

    # === 重复内容检测 ===
    dup_groups = [v for v in dup_map.values() if len(v) > 1]
    if dup_groups:
        print(f"\n♻️ 检测到重复内容（不同文件名但相同图片）: {len(dup_groups)} 组")
        for g in dup_groups[:3]:
            print(f"   {g}")
    else:
        print("\n✔️ 没有重复内容")

    # === 展示未处理 ===
    if new_files:
        print(f"\n📄 未处理文件（前 {SHOW_TOP} 个）:")
        for f in new_files[:SHOW_TOP]:
            print(f"   {f}")
    else:
        print("\n🎉 全部已处理，无需操作")

    # === 导出清单 ===
    if EXPORT_TXT and new_files:
        out_path = os.path.join(SRC, "待处理清单.md")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("# 待去背清单\n\n")
            f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
            f.write("| 序号 | 文件名 |\n")
            f.write("|------|--------|\n")
            for i, name in enumerate(new_files, 1):
                f.write(f"| {i} | {name} |\n")
        print(f"\n📝 已导出: {out_path}")


if __name__ == "__main__":
    main()
