"""检查豆包DOM中所有含DS标题的消息"""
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
                var found = [];
                for (var j = 0; j < lines.length; j++) {
                    var l = lines[j].trim();
                    // Match DS followed by 4 digits at end of line
                    if (/DS\\d{4}$/.test(l) && l.length > 30) {
                        found.push(l.substring(0, 120));
                    }
                }
                if (found.length > 0) {
                    var startsWithRule = t.startsWith('[强制规则]');
                    result.push({
                        idx: i,
                        isUser: startsWithRule,
                        titles: found
                    });
                }
            }
            // Sort by idx
            return JSON.stringify(result);
        }""")

        import json
        data = json.loads(items)
        if data:
            for d in data:
                role = "👤用户" if d["isUser"] else "🤖AI"
                print(f"{role}[{d['idx']}]:")
                for s in d["titles"]:
                    sku = s[-6:]  # DSxxxx
                    print(f"  {sku}: {s}")
        else:
            print("没有含标题的消息")

        await browser.close()

asyncio.run(main())
