import os
import json
import hashlib
import glob
import shutil

from datetime import datetime

SRC = r"D:\Semems\2印花\ai\Lovart"
RAW_DIR = os.path.join(SRC, "raw")
DONE_DIR = os.path.join(SRC, "done")
TRACK_FILE = os.path.join(SRC, ".meitu_track.json")

EXPORT_TXT = True
SHOW_TOP = 10

# ==============================
# md5 计算
# ==============================
def md5(file_path):
    with open(file_path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()

# ==============================
# 主流程
# ==============================
def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    os.makedirs(DONE_DIR, exist_ok=True)

    # 读取 track
    if not os.path.exists(TRACK_FILE):
        processed = set()
    else:
        try:
            track_data = json.load(open(TRACK_FILE, "r", encoding="utf-8"))
            processed = set(track_data.get("processed_source_md5", []))
        except Exception as e:
            print(f"❌ track 文件损坏: {e}")
            return

    # 扫描 raw 目录
    images = sorted(glob.glob(os.path.join(RAW_DIR, "*.png")))
    new_files = []
    dup_map = {}

    for img in images:
        h = md5(img)
        dup_map.setdefault(h, []).append(os.path.basename(img))
        if h not in processed:
            new_files.append((img, h))

    print(f"📦 总图片: {len(images)}, 已处理: {len(processed)}, 待处理: {len(new_files)}")

    # 显示重复
    dup_groups = [v for v in dup_map.values() if len(v) > 1]
    if dup_groups:
        print(f"♻️ 检测到 {len(dup_groups)} 组重复内容")
        for g in dup_groups[:3]:
            print(f"   {g}")

    # 展示待处理
    if new_files:
        print(f"\n📄 待处理首批 {SHOW_TOP} 张:")
        for f, _ in new_files[:SHOW_TOP]:
            print(f"   {os.path.basename(f)}")
    else:
        print("\n🎉 全部已处理")

    # 导出清单
    if EXPORT_TXT and new_files:
        out_path = os.path.join(SRC, "待处理清单.md")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write("# 待去背清单\n\n")
            f.write(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
            f.write("| 序号 | 文件名 |\n")
            f.write("|------|--------|\n")
            for i, (fpath, _) in enumerate(new_files, 1):
                f.write(f"| {i} | {os.path.basename(fpath)} |\n")
        print(f"\n📝 已导出待处理清单: {out_path}")

    # 自动归档处理过的图片
    for fpath, h in new_files:
        dest = os.path.join(DONE_DIR, os.path.basename(fpath))
        try:
            shutil.move(fpath, dest)
            processed.add(h)
        except Exception as e:
            print(f"⚠️ 移动失败 {fpath}: {e}")

    # 更新 track
    with open(TRACK_FILE, "w", encoding="utf-8") as f:
        json.dump({"processed_source_md5": list(processed)}, f, ensure_ascii=False, indent=2)

    print(f"\n✅ 已归档并更新 track 文件，流水线完成。")


if __name__ == "__main__":
    main()
