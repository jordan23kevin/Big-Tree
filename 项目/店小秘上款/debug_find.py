
import sys
sys.path.insert(0, 'E:/Codex/script/店小秘上款2.0')
from playwright.async_api import async_playwright
import asyncio

async def debug_find_target():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else None
        if not ctx:
            print("No context")
            return
        
        from actions.browser_ops import find_page
        target = find_page(ctx, "quoteEdit")
        print(f"find_page result: {target}")
        if target:
            print(f"Target URL: {target.url}")
            print("Found target!")
        else:
            print("Target NOT found!")

        print("\nAll pages URL:")
        for i, page in enumerate(ctx.pages):
            print(f"  [{i}] {page.url}")

if __name__ == "__main__":
    asyncio.run(debug_find_target())
