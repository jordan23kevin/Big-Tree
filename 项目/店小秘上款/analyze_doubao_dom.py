"""
分析豆包页面DOM结构，看看能不能直接提取标题而不需要DeepSeek。
"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()

        doubao = None
        for pg in ctx.pages:
            if "doubao" in pg.url.lower():
                doubao = pg
                break

        if not doubao:
            print("找不到豆包页面")
            await browser.close()
            return

        await doubao.bring_to_front()
        await asyncio.sleep(1)

        # 方法1: 看 body.innerText 最后面的样子
        text = await doubao.evaluate("document.body.innerText")
        lines = text.split("\n")
        print("=== 页面文本最后40行 ===")
        for i, line in enumerate(lines[-40:]):
            print(f"  {len(lines)-40+i}: {line[:120]}")

        print(f"\n=== 总行数: {len(lines)} ===")

        # 方法2: 找所有可能的消息容器元素
        selectors = [
            "[class*=message]", "[class*=msg]", "[class*=chat]",
            "[class*=conversation]", "[class*=dialog]", "[class*=assistant]",
            "[class*=response]", "[class*=reply]", "[class*=answer]",
            "[class*=content-item]", "[class*=bubble]",
            "[data-role=assistant]", "[data-role=user]",
            "article", "section",
        ]
        for sel in selectors:
            try:
                count = await doubao.evaluate(f"document.querySelectorAll('{sel}').length")
                if count > 0:
                    # Get the inner text of the last element
                    last_text = await doubao.evaluate(f"""
                        (() => {{
                            var els = document.querySelectorAll('{sel}');
                            var last = els[els.length - 1];
                            return last ? last.innerText.substring(0, 300) : 'N/A';
                        }})()
                    """)
                    print(f"\n[{sel}] count={count}")
                    print(f"  last el text: {last_text[:200]}")
            except Exception as e:
                pass

        # 方法3: 试一下纯文本的before_len提取方式
        before_len = await doubao.evaluate("document.body.dataset.doubaoBeforeLen || '0'")
        print(f"\n=== before_len = {before_len} ===")

        # 方法4: 尝试找最后一个包含SKU格式的文本块
        import re
        sku_pattern = r'DS\d{4}'
        sku_lines = [(i, l.strip()) for i, l in enumerate(lines) if re.search(sku_pattern, l)]
        print(f"\n=== 含DSxxxx的行 ({len(sku_lines)}行) ===")
        for idx, (line_no, line) in enumerate(sku_lines[-10:]):
            print(f"  L{line_no}: {line[:150]}")

        await browser.close()

asyncio.run(main())
