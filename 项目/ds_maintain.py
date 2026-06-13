#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DS 文件夹维护工具 v1.0
功能：
  1. 查找重复图片（md5 去重），旧保留新移走
  2. 删除空文件夹
  3. 重新编号连续

用法：
  python3 ds_maintain.py              # 检查状态
  python3 ds_maintain.py --clean      # 清理空文件夹 + 去重
  python3 ds_maintain.py --reindex    # 重新编号连续
  python3 ds_maintain.py --all        # 全流程：去重→删空→重编号
"""

import os
import hashlib
import shutil
import re
import sys
import json

OAI = r"D:\Semems\0AI"
DUP_DIR = os.path.join(OAI, "重复")


def get_ds_dirs():
    """获取所有 DS 文件夹，按编号排序"""
    all_dirs = []
    for d in os.listdir(OAI):
        if d.startswith("DS") and os.path.isdir(os.path.join(OAI, d)) and d != "重复":
            try:
                num = int(re.search(r"\d+", d).group())
                all_dirs.append((num, d))
            except:
                pass
    all_dirs.sort()
    return [d for _, d in all_dirs]


def md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def find_duplicates():
    """查找重复图片，返回 (old_ds, new_ds, filename) 列表"""
    all_dirs = get_ds_dirs()
    md5_map = {}
    for d in all_dirs:
        d_path = os.path.join(OAI, d)
        for f in os.listdir(d_path):
            if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".bmp")):
                full = os.path.join(d_path, f)
                try:
                    h = md5(full)
                    md5_map.setdefault(h, []).append((d, f, full))
                except:
                    pass

    duplicates = []
    for h, files in md5_map.items():
        if len(files) > 1:
            files.sort(key=lambda x: x[0])  # 按 DS 编号排序
            keep = files[0]  # 保留旧的（编号小）
            dups = files[1:]  # 移走新的（编号大）
            for d, f, full in dups:
                duplicates.append((keep[0], d, f))
    return duplicates


def clean_duplicates():
    """清理重复：旧的保留，新的移走"""
    os.makedirs(DUP_DIR, exist_ok=True)
    dups = find_duplicates()
    if not dups:
        print("✅ 无重复图片")
        return

    moved_dirs = set()
    for keep_ds, dup_ds, fname in dups:
        moved_dirs.add(dup_ds)

    for d in sorted(moved_dirs):
        src = os.path.join(OAI, d)
        dst = os.path.join(DUP_DIR, d)
        if not os.path.exists(dst):
            shutil.move(src, dst)
            print(f"  移动 {d} → 重复/")
    print(f"  共 {len(moved_dirs)} 个重复文件夹已移走")


def clean_empty():
    """删除空文件夹"""
    all_dirs = get_ds_dirs()
    empty = []
    for d in all_dirs:
        d_path = os.path.join(OAI, d)
        files = [f for f in os.listdir(d_path) if not f.startswith(".")]
        if not files:
            empty.append(d)

    if not empty:
        print("✅ 无空文件夹")
        return

    for d in empty:
        shutil.rmtree(os.path.join(OAI, d))
        print(f"  删除: {d}")
    print(f"  共删除 {len(empty)} 个空文件夹")


def reindex():
    """重新编号为连续"""
    all_dirs = get_ds_dirs()
    renames = []
    for i, d in enumerate(all_dirs):
        new_num = i + 1
        new_name = f"DS{new_num:04d}"
        if d != new_name:
            renames.append((d, new_name))

    if not renames:
        print("✅ 编号已连续")
        return

    print(f"  重命名 {len(renames)} 个文件夹...")
    # 先改临时名防冲突
    temp_map = {}
    for old, new in renames:
        temp = f"DS_TEMP_{new[2:]}"
        os.rename(os.path.join(OAI, old), os.path.join(OAI, temp))
        temp_map[temp] = new

    for temp, new in temp_map.items():
        os.rename(os.path.join(OAI, temp), os.path.join(OAI, new))
        print(f"    {temp.replace('DS_TEMP_', 'DS')} → {new}")

    final = get_ds_dirs()
    print(f"  最终: DS0001~DS{len(final):04d}，共 {len(final)} 个")


def status():
    """显示当前状态"""
    all_dirs = get_ds_dirs()
    total = len(all_dirs)
    print(f"\n📦 DS 文件夹: {total} 个")

    # 空文件夹
    empty = [d for d in all_dirs if not [f for f in os.listdir(os.path.join(OAI, d)) if not f.startswith(".")]]
    if empty:
        print(f"⚠  空文件夹: {len(empty)} 个")
    else:
        print(f"✅ 无空文件夹")

    # 重复
    dups = find_duplicates()
    if dups:
        print(f"⚠  重复图片: {len(dups)} 组")
        for keep, dup, f in dups[:5]:
            print(f"     {dup} → 与 {keep} 重复")
        if len(dups) > 5:
            print(f"     ... 还有 {len(dups)-5} 组")
    else:
        print(f"✅ 无重复图片")

    # 编号连续性
    nums = [int(re.search(r"\d+", d).group()) for d in all_dirs]
    expected = list(range(1, total + 1))
    if nums == expected:
        print(f"✅ 编号连续: DS0001~DS{total:04d}")
    else:
        gaps = [e for e in expected if e not in nums]
        print(f"⚠ 编号不连续，缺 {len(gaps)} 个编号")


def main():
    if len(sys.argv) == 1:
        status()
        return

    args = set(sys.argv[1:])
    do_all = "--all" in args
    do_clean = "--clean" in args or do_all
    do_reindex = "--reindex" in args or do_all

    if do_clean:
        print("▶ 去重...")
        clean_duplicates()
        print("▶ 删空...")
        clean_empty()

    if do_reindex:
        print("▶ 重编号...")
        reindex()

    print("\n▶ 最终状态:")
    status()


if __name__ == "__main__":
    main()
