"""
do_extract_title_local.py — 从豆包DOM直接提取标题，不依赖DeepSeek API

方案：
1. 找到所有 div[class*="inner-item"] 元素（消息容器）
2. 取最后一个不含 "[强制规则]" 且包含 SKU 的元素（即最新的AI回复）
3. 从此元素的 innerText 提取 CN 标题（第一行含 SKU）和 EN 标题（第二行含 SKU）
"""
import asyncio
import re


def parse_response(text: str, sku: str) -> tuple[str, str]:
    """从AI回复文本中解析CN和EN标题"""
    lines = text.split("\n")
    cn, en = "", ""

    # 找所有以 SKU 结尾的行
    title_lines = [
        line.strip() for line in lines
        if line.strip().endswith(sku) and len(line.strip()) > 30
    ]

    if len(title_lines) >= 2:
        cn, en = title_lines[0], title_lines[1]
    elif len(title_lines) == 1:
        # 只有一行——看是中文还是英文
        if re.search(r'[\u4e00-\u9fff]', title_lines[0]):
            cn = title_lines[0]
        else:
            en = title_lines[0]

    return cn, en


async def do_extract_title_local(page, sku: str) -> tuple[str, str]:
    """从豆包DOM直接提取标题（无 DeepSeek API）"""

    await page.bring_to_front()

    # 1. 轮询等回复（同原先逻辑）
    for _ in range(30):
        body = await page.evaluate("document.body.innerText")
        if body and body.count(sku) >= 4:
            break
        await asyncio.sleep(2)

    # 2. 用DOM选择器找最后的AI回复
    text = await page.evaluate(f"""() => {{
        var items = document.querySelectorAll('div[class*="inner-item"]');
        var lastAI = null;
        for (var i = items.length - 1; i >= 0; i--) {{
            var t = items[i].innerText || '';
            if (t.includes('{sku}') && !t.startsWith('[强制规则]')) {{
                lastAI = t;
                break;
            }}
        }}
        return lastAI || '';
    }}""")

    if not text:
        print("  [WARN] 找不到AI回复元素")
        return "", ""

    # 3. 解析CN和EN标题
    cn, en = parse_response(text, sku)

    if cn and en:
        print(f"  [本地提取] CN({len(cn)}字) / EN({len(en)}chars)")
    elif cn:
        print(f"  [本地提取] 仅CN({len(cn)}字), EN为空")
    elif en:
        print(f"  [本地提取] 仅EN({len(en)}chars), CN为空")
    else:
        print("  [WARN] 本地提取失败，未找到标题行")

    return cn, en


# ===================== 测试 =====================
if __name__ == "__main__":
    async def test():
        from playwright.async_api import async_playwright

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
                return

            # 测试提取最后一个SKU的标题（DS0050）
            cn, en = await do_extract_title_local(doubao, "DS0050")
            print(f"\n结果:")
            print(f"  CN: {cn}")
            print(f"  EN: {en}")

            await browser.close()

    asyncio.run(test())
