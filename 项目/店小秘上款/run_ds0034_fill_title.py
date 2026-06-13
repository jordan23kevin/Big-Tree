"""补填 DS0034 的标题（只跑 title_fill 步骤，跳过已完成的其他步骤）"""
import sys, os, asyncio
sys.path.insert(0, os.path.dirname(__file__))

from core.state import mark_step_done, is_step_done
from actions.product import get_cached_title

async def main():
    from playwright.async_api import async_playwright
    
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()
        
        sku = "DS0034"
        
        # 找 quoteEdit 页面（如果有的话）
        target = None
        for pg in ctx.pages:
            if "quoteEdit" in pg.url:
                target = pg
                print(f"找到已有 quoteEdit: {pg.url[:60]}")
                break
        
        # 如果没有 quoteEdit，通过在线产品页重新引用 IN01
        if not target:
            from actions.browser_ops import do_reference, find_page
            pl = find_page(ctx, "pageList/online")
            if pl:
                print("引用 IN01 打开编辑页...")
                target = await do_reference(ctx, pl)
                await asyncio.sleep(2)
        
        if not target:
            print("[ERROR] 无法打开 quoteEdit 页面")
            return
        
        # 读取标题
        cn, en = get_cached_title(sku)
        if not cn:
            print(f"[ERROR] {sku} 没有标题缓存")
            return
        
        print(f"CN: {cn[:50]}...")
        if en:
            print(f"EN: {en[:50]}...")
        
        # 填入标题
        from actions.browser_ops import do_fill_titles
        await do_fill_titles(target, cn, en)
        mark_step_done(sku, "title_fill")
        print(f"[OK] {sku} title_fill 完成")
        
        await browser.close()

asyncio.run(main())
