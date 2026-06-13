"""
分析豆包的消息DOM结构，找AI回复的具体容器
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

        # 找出每个message元素的详细信息
        info = await doubao.evaluate("""() => {
            var msgs = document.querySelectorAll('[class*=message]');
            var results = [];
            for (var i = 0; i < msgs.length; i++) {
                var el = msgs[i];
                var text = (el.innerText || '').substring(0, 100);
                var html20 = (el.innerHTML || '').substring(0, 200);
                var className = el.className || '';
                var role = el.getAttribute('data-role') || el.getAttribute('role') || '';
                var tag = el.tagName;
                results.push({
                    idx: i,
                    tag: tag,
                    class: className.substring(0, 80),
                    role: role,
                    text: text.replace(/\\n/g, ' '),
                    html20: html20.replace(/</g, '<'),
                    childCount: el.children.length,
                });
            }
            return JSON.stringify(results);
        }""")
        import json
        data = json.loads(info)
        for d in data:
            print(f"  [{d['idx']}] <{d['tag']}> class='{d['class']}' role='{d['role']}' ch={d['childCount']}")
            print(f"      text: {d['text'][:100]}")
            print(f"      html: {d['html20'][:100]}")
            print()

        # 也看看有没有 data-role=assistant 的元素
        roles = await doubao.evaluate("""() => {
            var all = document.querySelectorAll('[data-role], [role]');
            var res = [];
            for (var i = 0; i < all.length; i++) {
                var el = all[i];
                var role = el.getAttribute('data-role') || el.getAttribute('role') || '';
                if (role) {
                    res.push({role: role, tag: el.tagName, class: (el.className || '').substring(0, 60), text: (el.innerText || '').substring(0, 80)});
                }
            }
            return JSON.stringify(res);
        }""")
        import json as _j2
        roles_data = _j2.loads(roles)
        print("\n=== 带 role 属性的元素 ===")
        for r in roles_data:
            print(f"  role='{r['role']}' <{r['tag']}> class='{r['class']}'")
            print(f"    text: {r['text']}")

        await browser.close()

asyncio.run(main())
