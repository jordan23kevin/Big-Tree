"""发布 DS0034 + 继续跑 DS0035-DS0058"""
import sys, os, asyncio
sys.path.insert(0, os.path.dirname(__file__))

from core.state import reset_sku, get_sku_state, mark_step_done
from core.workflow import process_sku, STEPS

async def publish_sku(sku: str) -> bool:
    """仅执行发布步骤"""
    from playwright.async_api import async_playwright
    from actions.browser_ops import do_publish_product, find_page

    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()

        target = find_page(ctx, "quoteEdit")
        if not target:
            print(f"[ERROR] {sku} 找不到 quoteEdit 页面")
            return False

        await do_publish_product(target)
        mark_step_done(sku, "publish")
        print(f"[OK] {sku} 已发布")
        await browser.close()
        return True

# 1. 发布 DS0034
print("=" * 50)
print("1. 发布 DS0034")
print("=" * 50)
import asyncio
success = asyncio.run(publish_sku("DS0034"))

# 2. 重置 DS0035（旧版遗留状态）和 DS0036（旧版部分完成）
print("\n" + "=" * 50)
print("2. 重置旧状态并继续")
print("=" * 50)
for sku in ["DS0035", "DS0036"]:
    s = get_sku_state(sku)
    done = [k for k,v in s.get("steps",{}).items() if v=="done"]
    if done:
        reset_sku(sku)
        print(f"  {sku} 已重置（旧状态: {done}）")

# 3. 跑 DS0035-DS0058
start, end = 35, 58
for num in range(start, end + 1):
    sku = f"DS{num:04d}"
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir):
        print(f"[SKIP] {sku} - 目录不存在")
        continue

    s = get_sku_state(sku)
    done = [st for st in STEPS if s.get("steps",{}).get(st)=="done"]
    print(f"\n--- {sku} ({len(done)}/{len(STEPS)} steps done) ---")
    try:
        ok = process_sku(sku)
        print(f"[{'OK' if ok else 'FAIL'}] {sku}")
    except Exception as e:
        print(f"[ERROR] {sku}: {e}")
    
    # 每跑完一个 SKU 停一下让页面释放
    import time; time.sleep(2)

print(f"\n{'='*50}")
print("完成")
