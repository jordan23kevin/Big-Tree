"""
Step 1: 发布 DS0035（手动调 publish）
Step 2: 从头跑 DS0036-DS0058（publish 已启用，每个 SKU 会点发布按钮）
"""
import sys, os, asyncio, time
sys.path.insert(0, os.path.dirname(__file__))

from core.state import get_sku_state, mark_step_done, reset_sku
from core.workflow import STEPS, process_sku


async def publish_single(sku: str) -> bool:
    """仅执行发布步骤"""
    from playwright.async_api import async_playwright
    from actions.browser_ops import do_publish_product, find_page, close_open_modals

    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()

        for pg in ctx.pages:
            await close_open_modals(pg)

        target = find_page(ctx, "add")
        if not target:
            target = find_page(ctx, "quoteEdit")
        if not target:
            print(f"[ERROR] {sku} 找不到编辑页面")
            await browser.close()
            return False

        print(f"  publishing {sku}...")
        await do_publish_product(target)
        mark_step_done(sku, "publish")
        print(f"  [OK] {sku} 已发布!")
        await browser.close()
        return True


def show_final_state():
    print(f"\n{'='*60}")
    print("最终状态")
    print(f"{'='*60}")
    for num in range(35, 59):
        sku = f"DS{num:04d}"
        s = get_sku_state(sku)
        done = [st for st in STEPS if s.get("steps", {}).get(st) == "done"]
        icon = "✅" if len(done) >= 10 else "❌"
        print(f"  {icon} {sku}: {len(done)}/10")
    print()


# ===== Step 1: 发布 DS0035 =====
print("=" * 60)
print("Step 1: 发布 DS0035")
print("=" * 60)

s35 = get_sku_state("DS0035")
done35 = [st for st in STEPS if s35.get("steps", {}).get(st) == "done"]
print(f"DS0035 当前: {done35}")

if "publish" in done35:
    print("DS0035 已发布，跳过")
else:
    asyncio.run(publish_single("DS0035"))
    time.sleep(3)

# ===== Step 2: 跑 DS0036-DS0058 =====
print(f"\n{'='*60}")
print("Step 2: 跑 DS0036-DS0058（每个都会发布）")
print(f"{'='*60}")

total = 59
for num in range(36, total):
    sku = f"DS{num:04d}"
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir):
        print(f"[SKIP] {sku} - 目录不存在")
        continue

    print(f"\n{'─'*50}")
    print(f">>> {sku} ({(num-35)}/{(total-36)})")
    print(f"{'─'*50}")

    ok = process_sku(sku)
    s2 = get_sku_state(sku)
    done2 = [st for st in STEPS if s2.get("steps", {}).get(st) == "done"]

    if ok:
        print(f"[OK] {sku} → {len(done2)}/10")
        if "publish" in done2:
            print(f"  ✅ {sku} 已发布!")
    else:
        print(f"[FAIL] {sku} → {len(done2)}/10")
        show_final_state()
        sys.exit(1)

    time.sleep(2)

show_final_state()
print("\n全部 SKU 已完成上款并发布！")
