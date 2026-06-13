import sys, traceback, asyncio
sys.path.insert(0, "E:\\Codex\\script\\店小秘上款2.0")
from playwright.async_api import async_playwright

async def debug_run():
    p = await async_playwright().start()
    browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
    ctx = browser.contexts[0]
    
    target = None
    pl = None
    for pg in ctx.pages:
        if "quoteEdit" in pg.url:
            target = pg
        if "pageList/online" in pg.url:
            pl = pg
    
    print(f"target(quoteEdit): {target is not None}")
    print(f"pl(pageList): {pl is not None}")
    
    from actions.browser_ops import do_reference, close_open_modals
    
    # Close any open modals first
    for pg in ctx.pages:
        await close_open_modals(pg)
    await asyncio.sleep(0.5)
    
    print("=== Starting reference ===")
    target = await do_reference(ctx, pl or target)
    print(f"After reference, target: {target is not None}")
    
    if target:
        print("=== Starting category ===")
        from actions.browser_ops import do_select_category
        try:
            await do_select_category(target, ctx)
            print("Category: SUCCESS")
        except Exception as e:
            print(f"Category: FAILED - {e}")
            traceback.print_exc()
    
    await browser.close()
    await p.stop()

asyncio.run(debug_run())
