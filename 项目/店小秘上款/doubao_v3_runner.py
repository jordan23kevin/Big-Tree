"""
doubao_v3_runner.py — 使用 v3 工业版上传代替原 do_doubao_send

使用方法（不碰原文件，运行时替换）：
    cd E:\\Codex\\script\\店小秘上款2.0
    python E:\\Hermes\\项目\\店小秘上款\\doubao_v3_runner.py process_sku DSxxxx

示例：
    python E:\\Hermes\\项目\\店小秘上款\\doubao_v3_runner.py process_sku DS0082

原理：在 workflow.py import browser_ops 之前，先把 browser_ops.do_doubao_send
替换为 doubao_v3 版本，原文件零修改。
"""

import sys
import os

# 把 Hermes 项目目录加到 sys.path
HERMES_PROJECT = r"E:\Hermes\项目\店小秘上款"
sys.path.insert(0, HERMES_PROJECT)

# 预先 patch browser_ops 模块 BEFORE workflow import
# 先 import 原模块替换，再让 workflow import 时拿到已替换的版本
import actions.browser_ops
from doubao_v3 import do_doubao_send_v3

actions.browser_ops.do_doubao_send = do_doubao_send_v3

print("[doubao_v3_runner] ✅ 已替换 do_doubao_send → v3 工业版")

# --- 以下跑正常流程 ---
if __name__ == "__main__":
    # 切换到 codex 脚本目录（让相对 import 生效）
    codex_dir = r"E:\Codex\script\店小秘上款2.0"
    os.chdir(codex_dir)

    if len(sys.argv) < 2:
        print("用法：doubao_v3_runner.py <command> [args...]")
        print("命令：process_sku DSxxxx  |  scheduler")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "process_sku" and len(sys.argv) >= 3:
        sku = sys.argv[2]
        print(f"[doubao_v3_runner] 运行单个 SKU: {sku}")

        import asyncio
        from core.state import _load as load_state, _save as save_state

        # 重置 state（只保留目标 SKU，清空 steps）
        state = load_state()
        if sku in state.get("skus", {}):
            del state["skus"][sku]
        if "skus" not in state:
            state["skus"] = {}
        state["skus"][sku] = {"steps": {}, "status": "pending"}
        save_state(state)

        # 运行 workflow
        from core.workflow import process_sku_async

        async def run():
            # 处理浏览器/CDP 连接...
            pass

        print("请先启动 CDP 浏览器，然后调用 process_sku_async")
        print(f"预计命令：PYTHONUNBUFFERED=1 python -c \"from core.workflow import process_sku_async; import asyncio; asyncio.run(process_sku_async('{sku}', ...))\"")

    elif cmd == "scheduler":
        print("[doubao_v3_runner] 运行全量 scheduler")
        from core.scheduler import main
        main()

    else:
        print(f"未知命令: {cmd}")
