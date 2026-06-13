
import sys
sys.path.insert(0, 'E:/Codex/script/店小秘上款2.0')
from core.workflow import process_sku_async
from playwright.async_api import async_playwright
import asyncio

async def debug():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else None
        if not ctx:
            print("No context found")
            return False
        
        doubao = None
        for pg in ctx.pages:
            if "doubao" in pg.url.lower() and "chat" in pg.url:
                doubao = pg; break
        
        print("Starting DS0050 debug...")
        result = await process_sku_async('DS0050', ctx, doubao, print)
        print(f"Result: {result}")
        
        from core.state import is_step_done
        print(f"images step done: {is_step_done('DS0050', 'images')}")

if __name__ == "__main__":
    asyncio.run(debug())
