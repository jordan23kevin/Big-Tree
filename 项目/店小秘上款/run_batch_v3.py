"""
run_batch_v3.py — 店小秘上款批量运行器（v4 启动器版）

功能：
1. 单实例锁（防多开）
2. 精准清理残留 run_batch 进程
3. Watchdog 自动重启（最多3次）
4. 日志文件追踪
5. 使用 doubao v3 工业版上传
"""

import os
import sys
import time
import psutil
import atexit
import traceback
import asyncio
from datetime import datetime

# ========== 配置区 ==========
LOCK_FILE = os.path.join(os.path.dirname(__file__), "run_batch.lock")
LOG_FILE = os.path.join(os.path.dirname(__file__), "run_batch.log")
SCRIPT_KEYWORD = "run_batch_v3.py"
MAX_RESTART = 3
RESTART_DELAY = 3
# ============================

# ========== 日志系统 ==========
def log(msg):
    t = datetime.now().strftime("%H:%M:%S")
    line = f"[{t}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")

# ========== 单实例锁 ==========
def acquire_lock():
    if os.path.exists(LOCK_FILE):
        try:
            with open(LOCK_FILE, "r") as f:
                old_pid = int(f.read().strip())
            if psutil.pid_exists(old_pid):
                log(f"❌ 已有实例运行中 PID={old_pid}")
                sys.exit(1)
            else:
                log("⚠️ 发现死锁文件，自动清理")
                os.remove(LOCK_FILE)
        except Exception:
            os.remove(LOCK_FILE)
    with open(LOCK_FILE, "w") as f:
        f.write(str(os.getpid()))
    log(f"🔒 获取锁成功 PID={os.getpid()}")

def release_lock():
    if os.path.exists(LOCK_FILE):
        os.remove(LOCK_FILE)
        log("🔓 锁已释放")

atexit.register(release_lock)

# ========== 精准清理残留进程 ==========
def kill_old_process():
    current_pid = os.getpid()
    killed = 0
    # 获取所有祖先 PID，避免杀自己或 Hermes 进程
    ancestors = set()
    try:
        cur = psutil.Process(current_pid)
        ancestors.add(current_pid)
        for p in cur.parents():
            ancestors.add(p.pid)
    except Exception:
        pass

    for p in psutil.process_iter(['pid', 'name', 'cmdline']):
        try:
            if p.info['pid'] in ancestors:
                continue
            if p.info['pid'] == current_pid:
                continue
            cmd = " ".join(p.info['cmdline'] or [])
            if SCRIPT_KEYWORD in cmd:
                log(f"🔪 杀残留进程 PID={p.pid}")
                p.kill()
                killed += 1
        except Exception:
            pass
    if killed > 0:
        log(f"🧹 共清理 {killed} 个残留进程")
        time.sleep(2)
    return killed

# ========== Watchdog（自动重启） ==========
def run_with_watchdog(main_func):
    restart_count = 0
    while restart_count <= MAX_RESTART:
        try:
            log("🚀 启动主流程")
            main_func()
            log("✅ 主流程正常结束")
            return
        except Exception as e:
            log(f"💥 崩溃：{e}")
            log(traceback.format_exc())
            restart_count += 1
            if restart_count > MAX_RESTART:
                log(f"❌ 超过最大重启次数（{MAX_RESTART}），退出")
                return
            log(f"🔄 准备重启 ({restart_count}/{MAX_RESTART})")
            time.sleep(RESTART_DELAY)

# ========== 批量运行主逻辑（原 run_batch_v3 内容） ==========
def main():
    # === 0. 设置路径到本地项目 ===
    CODEX_DIR = r'E:\Hermes\项目\店小秘上款'
    sys.path.insert(0, CODEX_DIR)
    os.chdir(CODEX_DIR)

    # === 1. 使用本地项目文件（不引用原项目）===
    # sys.path 已指向本目录，直接导入本地 actions/core
    import actions.browser_ops
    from doubao_v4 import do_doubao_send_v4
    actions.browser_ops.do_doubao_send = do_doubao_send_v4
    log("✅ 已替换 do_doubao_send → v4 自适应版")

    # === 2. 重置 state 只包含要跑的 SKU ===
    from core.state import _load as load_state, _save as save_state

    skip_skus = set()
    keywords = ['正', '主图', 'model', 'front', 'tee', 'T恤']

    def should_skip(sku):
        if sku in skip_skus:
            return True
        d = fr'D:\Semems\0AI\{sku}'
        if not os.path.isdir(d):
            return True
        # 已有 title.md 说明上款已完，跳过
        if os.path.exists(os.path.join(d, 'title.md')):
            return True
        for fname in os.listdir(d):
            if any(kw in fname for kw in keywords):
                return False
        return True  # 无T恤图

    target_skus = [f'DS{num:04d}' for num in range(251, 260)]
    to_run = [s for s in target_skus if not should_skip(s)]
    log(f"要跑的 SKU: {to_run}")
    log(f"共 {len(to_run)} 个")

    # 重置 state
    state = load_state()
    state['skus'] = {}
    for sku in to_run:
        state['skus'][sku] = {'steps': {}, 'status': 'pending'}
    save_state(state)
    log(f"✅ State 已重置，共 {len(to_run)} 个 SKU")

    # === 3. 逐个运行 ===
    from core.workflow import process_sku_async
    from actions.browser_ops import find_page
    from playwright.async_api import async_playwright

    async def run_all():
        async with async_playwright() as pw:
            browser = await pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = browser.contexts[0] if browser.contexts else None
            if not ctx:
                log("❌ 无浏览器上下文")
                return
            log(f"✅ 已连接 CDP，共 {len(ctx.pages)} 个页面")

            # 检查并创建必需页面
            from playwright.async_api import expect

            # 找/创建店小秘在线产品列表页
            pl = find_page(ctx, "pageList/online")
            if not pl:
                pl = await ctx.new_page()
                await pl.goto("https://www.dianxiaomi.com/web/popTemu/pageList/online", wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(2)
                log("✅ 已创建店小秘在线产品列表页")
            else:
                log("✅ 找到店小秘在线产品列表页")

            # 找/创建豆包页面
            doubao = find_page(ctx, "doubao.com/chat")
            if not doubao:
                doubao = await ctx.new_page()
                await doubao.goto("https://www.doubao.com/chat/", wait_until="domcontentloaded", timeout=30000)
                await asyncio.sleep(3)
                log("✅ 已创建豆包页")
            else:
                log(f"✅ 找到豆包页: {doubao.url[:60]}")

            success = 0
            failed = 0

            for i, sku in enumerate(to_run):
                log(f"\n{'='*50}")
                log(f"[{i+1}/{len(to_run)}] === {sku} ===")
                log(f"{'='*50}")

                try:
                    result = await process_sku_async(sku, ctx, doubao)
                    if result:
                        log(f"✅ {sku} 完成")
                        success += 1
                    else:
                        log(f"❌ {sku} 失败: 流程返回 False（可能引用页未打开或标题提取失败）")
                        failed += 1
                except Exception as e:
                    log(f"❌ {sku} 失败: {e}")
                    log(traceback.format_exc())
                    failed += 1
                    # 清理旧quoteEdit页面
                    for pg in ctx.pages:
                        if 'quoteEdit' in pg.url:
                            try:
                                await pg.close()
                            except:
                                pass

                # 两SKU之间休息一下（失败后多休息2秒让页面恢复）
                await asyncio.sleep(3)

            log(f"\n{'='*50}")
            log(f"批量完成！成功: {success}, 失败: {failed}")
            log(f"{'='*50}")

            await browser.close()

    asyncio.run(run_all())

# ========== 最终启动入口 ==========
if __name__ == "__main__":
    acquire_lock()          # 1. 防多开
    kill_old_process()      # 2. 清理孤儿进程
    run_with_watchdog(main) # 3. 启动 + 守护
