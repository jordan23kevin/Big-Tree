#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hermes Kill Manager v3 — Windows 专用工业级进程清理

设计原则：控制面（精准杀 PID 树）+ 清扫面（按 name/端口/cmdline 全局扫）

v3 相比 v1 的本质区别：
  ❌ 旧版用"家族关系"做保护 → 全世界都被保护了
  ✅ v3 精准 kill + 全局扫尾 + 双阶段清理 + CDP 专杀
"""

import psutil
import subprocess
import time
import os
import sys
from typing import Set, List, Optional

# ==============================
# 配置区
# ==============================

# 自动化浏览器（只杀带 CDP 标记的，不碰用户日常浏览器）
def sweep_browsers(protected: Set[int]):
    """按命令行特征杀自动化浏览器（带 --remote-debugging-port 的）"""
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if p.info["pid"] in protected:
                continue
            name = (p.info["name"] or "").lower()
            if name not in ("chrome.exe", "msedge.exe"):
                continue
            if name in PROTECTED_NAMES:
                continue
            cmd = " ".join(p.info["cmdline"] or []).lower()
            # 只杀带自动化标记的浏览器进程
            if "--remote-debugging-port" in cmd or "--user-data-dir" in cmd or "chrometempprofile" in cmd:
                safe_kill(p.info["pid"])
        except Exception:
            pass

# 绝对不能杀的进程
PROTECTED_NAMES = {
    "bash.exe",
    "sh.exe",
    "sshd.exe",
    "doubao.exe",
    "wechat.exe",
    "qq.exe",
    "wxwork.exe",
    "aha_doctor.exe",
    "explorer.exe",
}

# 自动化脚本关键字（匹配命令行）
SCRIPT_KEYWORDS = [
    "--remote-debugging-port",
    "playwright",
    "run_fixed",
    "lovart",
    "meitu_batch",
    "meitu_sticker",
    "run_batch",
    "hengjia",
    "process_sku",
    "doubao",
    "dianxiaomi",
    "报活动",
    "export_prices",
    "quoteEdit",
    "续传",
]

CDP_PORTS = [9222, 9333]

# ==============================
# 工具函数
# ==============================

def get_descendants(pid: int) -> Set[int]:
    """只获取子孙 PID，不碰祖先"""
    result = set()
    try:
        parent = psutil.Process(pid)
        for child in parent.children(recursive=True):
            result.add(child.pid)
    except Exception:
        pass
    return result


def safe_kill(pid: int):
    """安全强制杀进程"""
    try:
        p = psutil.Process(pid)
        name = p.name() if hasattr(p, 'name') else '?'
        p.kill()
        print(f"  [杀] {name:<15} PID={pid}")
    except psutil.NoSuchProcess:
        pass
    except Exception as e:
        print(f"  [警告] PID={pid}: {e}")


# ==============================
# 核心：精准 kill 树
# ==============================

def kill_tree(pid: int, protected: Set[int]):
    """杀指定 PID + 所有子孙，保护和跳过"""
    if pid in protected:
        return

    targets = {pid} | get_descendants(pid)

    for t in sorted(targets):
        if t in protected:
            continue
        safe_kill(t)


# ==============================
# 核心：按名称清扫
# ==============================

def sweep_by_name(names: Set[str], protected: Set[int]):
    """按进程名清扫（跳过保护名单）"""
    for p in psutil.process_iter(["pid", "name"]):
        try:
            if p.info["pid"] in protected:
                continue
            name = (p.info["name"] or "").lower()
            if name in PROTECTED_NAMES:
                continue
            if name in names:
                safe_kill(p.info["pid"])
        except Exception:
            pass


# ==============================
# 核心：按命令行特征清扫
# ==============================

def sweep_by_cmdline(keywords: List[str], protected: Set[int]):
    """按命令行关键词清扫（跳过保护名单）"""
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if p.info["pid"] in protected:
                continue
            name = (p.info.get("name") or "").lower()
            if name in PROTECTED_NAMES:
                continue
            cmd = " ".join(p.info["cmdline"] or []).lower()
            if any(k.lower() in cmd for k in keywords):
                safe_kill(p.info["pid"])
        except Exception:
            pass


# ==============================
# 核心：端口占用清扫（CDP killer）
# ==============================

def sweep_cdp_ports(ports: List[int], protected: Set[int]):
    """杀占用指定端口的进程"""
    for port in ports:
        try:
            output = subprocess.check_output(
                f'netstat -ano | findstr ":{port}"',
                shell=True, timeout=5
            ).decode(errors="ignore")

            for line in output.splitlines():
                parts = line.split()
                if len(parts) >= 5:
                    try:
                        pid = int(parts[-1])
                        if pid not in protected and pid != 0:
                            safe_kill(pid)
                    except ValueError:
                        pass
        except subprocess.TimeoutExpired:
            print(f"  [超时] 查端口 {port} 超时")
        except Exception:
            pass


# ==============================
# 核心：清特殊进程（美图秀秀）
# ==============================

def sweep_extra(hard: bool = False):
    """清扫特殊进程"""
    extra_targets = ["xiuxiu.exe"]
    for p in psutil.process_iter(["pid", "name"]):
        try:
            name = (p.info["name"] or "").lower()
            if name in extra_targets:
                if hard:
                    safe_kill(p.info["pid"])
        except Exception:
            pass


# ==============================
# 主入口（工业级）
# ==============================

def kill_all(
    root_pids: Optional[List[int]] = None,
    protected: Optional[Set[int]] = None,
    cdp_ports: Optional[List[int]] = None,
    hard: bool = False,
):
    """
    工业级多阶段进程清理

    参数:
        root_pids: 要杀的主要任务 PID 列表
        protected: 保护 PID 集合（不会杀）
        cdp_ports: 要清理的 CDP 端口列表
        hard: 是否强力模式（杀美图等）
    """
    if protected is None:
        protected = set()

    if root_pids is None:
        root_pids = []

    if cdp_ports is None:
        cdp_ports = CDP_PORTS

    # 把自己也加入保护
    protected.add(os.getpid())

    print("=" * 55)
    print("Kill Manager v3 启动")
    print(f"  保护 PID: {len(protected)} 个")
    print(f"  根 PID:   {root_pids}")
    print("=" * 55)

    # ── Step 1: 精准 kill 树 ──
    print("\n▶ Step 1 — 精准 kill 树")
    for pid in root_pids:
        kill_tree(pid, protected)
    time.sleep(0.5)

    # ── Step 2: 自动化浏览器清扫（只杀带CDP标记的，不碰日常浏览器） ──
    print("\n▶ Step 2 — 自动化浏览器清扫")
    sweep_browsers(protected)
    time.sleep(0.3)

    # ── Step 3: 脚本关键字清扫 ──
    print("\n▶ Step 3 — 脚本关键字清扫")
    sweep_by_cmdline(SCRIPT_KEYWORDS, protected)
    time.sleep(0.3)

    # ── Step 4: CDP 端口清理 ──
    print("\n▶ Step 4 — CDP 端口清理")
    sweep_cdp_ports(cdp_ports, protected)
    time.sleep(0.3)

    # ── Step 5: 二次清理（防复活） ──
    print("\n▶ Step 5 — 二次清理")
    sweep_browsers(protected)
    sweep_by_cmdline(SCRIPT_KEYWORDS, protected)

    # ── Step 6: 强力模式额外清理 ──
    if hard:
        print("\n▶ Step 6 — 强力清理")
        sweep_extra(hard=True)

    # ── 最终验证 ──
    print("\n▶ 最终验证...")
    time.sleep(1)
    remaining = []
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if p.info["pid"] in protected:
                continue
            name = (p.info["name"] or "").lower()
            cmd = " ".join(p.info["cmdline"] or []).lower()
            # 只检查带自动化标记的浏览器
            if name in ("chrome.exe", "msedge.exe"):
                if "--remote-debugging-port" in cmd or "--user-data-dir" in cmd:
                    remaining.append(f"{name}({p.info['pid']})")
        except Exception:
            pass
    for p in psutil.process_iter(["pid", "cmdline"]):
        try:
            if p.info["pid"] in protected:
                continue
            cmd = " ".join(p.info["cmdline"] or []).lower()
            if any(k.lower() in cmd for k in SCRIPT_KEYWORDS):
                remaining.append(f"PID={p.info['pid']}")
        except Exception:
            pass

    if remaining:
        print(f"⚠ 残留: {remaining}")
    else:
        print("✅ 全部清除")

    print("=" * 55)
    return len(remaining) == 0


# ==============================
# CLI 入口
# ==============================

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Hermes Kill Manager v3")
    parser.add_argument("--pid", type=int, nargs="*", default=[], help="要杀的任务 PID")
    parser.add_argument("--cdp-ports", type=int, nargs="*", default=CDP_PORTS, help="CDP 端口")
    parser.add_argument("--hard", action="store_true", help="强力模式（杀美图等）")
    args = parser.parse_args()

    # 保护集合：Hermes + 当前 shell
    protected = {os.getpid()}

    kill_all(
        root_pids=args.pid,
        protected=protected,
        cdp_ports=args.cdp_ports,
        hard=args.hard,
    )
