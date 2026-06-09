"""归档：重命名已处理图片 → 剪切到DS文件夹"""
import os, shutil

SRC = r"D:\Semems\2印花\ai\Lovart\已处理"
DST = r"D:\Semems\0AI"
PREFIX = "260602"  # 按实际日期修改

def run():
    files = sorted([f for f in os.listdir(SRC) if f.endswith("_副本.png")],
                   key=lambda f: os.path.getmtime(os.path.join(SRC, f)))
    if not files:
        print("No files to archive"); return

    # Find next DS number
    existing = [d for d in os.listdir(DST) if d.startswith("DS") and os.path.isdir(os.path.join(DST, d))]
    next_num = 1
    if existing:
        nums = [int(d.replace("DS","")) for d in existing if d.replace("DS","").isdigit()]
        if nums: next_num = max(nums) + 1

    for i, fname in enumerate(files):
        new_name = f"{PREFIX}-{i+1:02d}.png"
        folder = f"DS{next_num+i:04d}"
        folder_path = os.path.join(DST, folder)
        os.makedirs(folder_path, exist_ok=True)

        src_path = os.path.join(SRC, fname)
        new_path = os.path.join(SRC, new_name)
        dst_path = os.path.join(folder_path, new_name)

        os.rename(src_path, new_path)
        shutil.move(new_path, dst_path)
        print(f"  {fname} -> {folder}/{new_name}")

    print(f"\nDone: {len(files)} files archived")

if __name__ == "__main__":
    run()