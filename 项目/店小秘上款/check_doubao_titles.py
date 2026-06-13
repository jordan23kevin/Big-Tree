"""检查豆包页面所有inner-item中的标题"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0]
        doubao = [pg for pg in ctx.pages if "doubao" in pg.url.lower()][0]

        items = await doubao.evaluate("""() => {
            var items = document.querySelectorAll('div[class*="inner-item"]');
            var result = [];
            for (var i = 0; i < items.length; i++) {
                var t = items[i].innerText || '';
                var lines = t.split(String.fromCharCode(10));
                var skus = [];
                for (var j = 0; j < lines.length; j++) {
                    var l = lines[j].trim();
                    if (/DS\\d{4}$/.test(l) && l.length > 30) {
                        skus.push(l.substring(0, 100));
                    }
                }
                if (skus.length > 0) {
                    result.push({idx: i, skus: skus});
                }
            }
            return JSON.stringify(result);
        }""")

        import json
        data = json.loads(items)
        if data:
            for d in data:
                print(f"消息[{d['idx']}]:")
                for s in d["skus"]:
                    print(f"  {s}")
        else:
            print("没有含标题的消息")

        await browser.close()

asyncio.run(main())
