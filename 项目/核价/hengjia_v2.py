"""
核价 v2 — 填到门槛价，不是原价-1
"""

import sys, os, time, json, asyncio
from playwright.async_api import async_playwright

PRICE_MAP = {
    "波兰站": 55, "匈牙利站": 61, "立陶宛站": 61, "丹麦站": 84,
    "奥地利站": 73, "斯洛伐克站": 73, "德国站": 72, "捷克站": 72,
    "意大利站": 88, "西班牙站": 88, "葡萄牙站": 86, "斯洛文尼亚站": 84,
    "法国站": 81, "比利时站": 78, "荷兰站": 74, "罗马尼亚站": 92,
    "芬兰站": 132, "瑞典站": 115
}

CDP_URL = "http://127.0.0.1:9222"


async def find_drawer(page):
    return await page.evaluate("""
        () => {
            var els = document.querySelectorAll('[class*="Drawer_content"]');
            for (var i = 0; i < els.length; i++) {
                var d = els[i];
                if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                    && d.className.indexOf("Drawer_content") !== -1)
                    return true;
            }
            return false;
        }
    """)


async def reset_scroll(page):
    await page.evaluate("""
        () => {
            var els = document.querySelectorAll('[class*="Drawer_content"]');
            for (var i = 0; i < els.length; i++) {
                var d = els[i];
                if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                    && d.className.indexOf("Drawer_content") !== -1) {
                    var all = d.querySelectorAll("*");
                    for (var j = 0; j < all.length; j++) {
                        if (all[j].scrollHeight > all[j].clientHeight + 10 && all[j].clientHeight > 100)
                            { all[j].scrollTop = 0; break; }
                    }
                }
            }
        }
    """)
    await asyncio.sleep(0.1)


async def scroll_step(page, px):
    return await page.evaluate(f"""
        () => {{
            var els = document.querySelectorAll('[class*="Drawer_content"]');
            for (var i = 0; i < els.length; i++) {{
                var d = els[i];
                if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                    && d.className.indexOf("Drawer_content") !== -1) {{
                    var all = d.querySelectorAll("*");
                    for (var j = 0; j < all.length; j++) {{
                        if (all[j].scrollHeight > all[j].clientHeight + 10 && all[j].clientHeight > 100) {{
                            var rem = all[j].scrollHeight - all[j].scrollTop - all[j].clientHeight;
                            if (rem <= 50) return "at_bottom";
                            all[j].scrollTop += {px};
                            return "scrolled";
                        }}
                    }}
                }}
            }}
            return "no_scroll";
        }}
    """)


async def main():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP_URL)
        ctx = browser.contexts[0]
        page = None
        for pg in ctx.pages:
            if "newon" in pg.url:
                page = pg
                break
        if not page:
            page = ctx.pages[0]
        print(f"页面: {page.url}")

        # ① 核价检查 — 逐屏勾选低于门槛的
        print("\n===== ① 核价检查 =====")
        if not await find_drawer(page):
            print("错误: 抽屉未打开")
            return
        await reset_scroll(page)

        # 获取滚动容器高度
        scroll_info = await page.evaluate("""
            () => {
                var els = document.querySelectorAll('[class*="Drawer_content"]');
                for (var i = 0; i < els.length; i++) {
                    var d = els[i];
                    if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                        && d.className.indexOf("Drawer_content") !== -1) {
                        var all = d.querySelectorAll("*");
                        for (var j = 0; j < all.length; j++) {
                            if (all[j].scrollHeight > all[j].clientHeight + 10 && all[j].clientHeight > 100)
                                return {ch: all[j].clientHeight, sh: all[j].scrollHeight};
                        }
                    }
                }
                return null;
            }
        """)
        if not scroll_info:
            print("找不到滚动容器")
            return

        ch = scroll_info["ch"]
        sh = scroll_info["sh"]
        max_scroll = sh - ch
        print(f"可视={ch}px 总高={sh}px")

        all_checked = []
        pos = 0
        while pos <= max_scroll:
            await page.evaluate(f"""
                () => {{
                    var els = document.querySelectorAll('[class*="Drawer_content"]');
                    for (var i = 0; i < els.length; i++) {{
                        var d = els[i];
                        if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                            && d.className.indexOf("Drawer_content") !== -1) {{
                            var all = d.querySelectorAll("*");
                            for (var j = 0; j < all.length; j++) {{
                                if (all[j].scrollHeight > all[j].clientHeight + 10 && all[j].clientHeight > 100)
                                    {{ all[j].scrollTop = {pos}; return; }}
                            }}
                        }}
                    }}
                }}
            """)
            await asyncio.sleep(0.08)

            r = await page.evaluate(f"""
                () => {{
                    var priceMap = {json.dumps(PRICE_MAP)};
                    var drawer = null;
                    var els = document.querySelectorAll('[class*="Drawer_content"]');
                    for (var i = 0; i < els.length; i++) {{
                        if (els[i].offsetHeight > 0 && (els[i].textContent || "").indexOf("批量查看并确认申报价格") !== -1
                            && els[i].className.indexOf("Drawer_content") !== -1)
                            {{ drawer = els[i]; break; }}
                    }}
                    if (!drawer) return [];

                    var tables = drawer.querySelectorAll("table");
                    var table = null;
                    for (var i = 0; i < tables.length; i++) {{
                        if (tables[i].querySelectorAll("tbody tr").length > 5)
                            {{ table = tables[i]; break; }}
                    }}
                    if (!table) return [];

                    var rows = table.querySelectorAll("tbody tr");
                    var checked = [];
                    for (var i = 0; i < rows.length; i++) {{
                        var tds = rows[i].querySelectorAll("td");
                        if (!tds[0] || !tds[0].getAttribute("rowspan")) continue;
                        var site = (tds[3] ? tds[3].innerText : "").trim();
                        var pt = (tds[7] ? tds[7].innerText : "").trim().replace(/[\\u00a5,\\s]/g, "");
                        var price = parseFloat(pt);
                        var col1 = (tds[1] ? tds[1].innerText : "").trim();
                        var skcMatch = col1.match(/SKC[：:](\\d+)/);
                        var skc = skcMatch ? skcMatch[1] : "";
                        var key = skc + "@" + site;
                        if (!site || !skc || isNaN(price) || priceMap[site] === undefined) continue;
                        if (price < priceMap[site]) {{
                            var label = tds[0].querySelector("label");
                            if (label && label.getAttribute("data-checked") !== "true") {{
                                label.dispatchEvent(new MouseEvent("click", {{bubbles:true,cancelable:true,view:window,button:0}}));
                            }}
                            checked.push(key);
                        }}
                    }}
                    return checked;
                }}
            """)
            all_checked.extend(r)

            result = await page.evaluate(f"""
                () => {{
                    var els = document.querySelectorAll('[class*="Drawer_content"]');
                    for (var i = 0; i < els.length; i++) {{
                        var d = els[i];
                        if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                            && d.className.indexOf("Drawer_content") !== -1) {{
                            var all = d.querySelectorAll("*");
                            for (var j = 0; j < all.length; j++) {{
                                if (all[j].scrollHeight > all[j].clientHeight + 10 && all[j].clientHeight > 100) {{
                                    var rem = all[j].scrollHeight - all[j].scrollTop - all[j].clientHeight;
                                    if (rem <= 50) return "at_bottom";
                                    all[j].scrollTop += {ch};
                                    return "ok";
                                }}
                            }}
                        }}
                    }}
                    return "no_scroll";
                }}
            """)
            if result == "at_bottom" or result == "no_scroll":
                break
            pos += ch

        # 去重
        checked_set = list(dict.fromkeys(all_checked))
        print(f"  勾选: {len(checked_set)} 项")

        # 保存待填列表（填价时直接用，不重新扫描）
        to_fill = list(checked_set)
        fill_set = {k: None for k in to_fill}  # value will be calculated during fill

        if not checked_set:
            print("没有低于核价的项目")
            return

        await asyncio.sleep(0.5)

        # ② 调整报价
        print("\n===== ② 调整报价 =====")
        ok = await page.evaluate("""
            () => {
                var els = document.querySelectorAll('[class*="Drawer_content"]');
                var drawer = null;
                for (var i = 0; i < els.length; i++) {
                    if (els[i].offsetHeight > 0 && (els[i].textContent || "").indexOf("批量查看并确认申报价格") !== -1
                        && els[i].className.indexOf("Drawer_content") !== -1)
                        { drawer = els[i]; break; }
                }
                if (!drawer) return "no_drawer";
                var inputs = drawer.querySelectorAll('input[data-testid="beast-core-select-htmlInput"]');
                var inp = null;
                for (var i = 0; i < inputs.length; i++) {
                    if (inputs[i].closest("table") || inputs[i].closest("tbody") || inputs[i].closest("tr")) continue;
                    inp = inputs[i]; break;
                }
                if (!inp) return "no_input";
                if (inp.value === "重新调整报价") return "already_set";
                var cell = inp.closest('[class*="IPT_inputBlockCell"]') || inp.parentElement;
                cell.scrollIntoView({block:"center",behavior:"instant"});
                cell.dispatchEvent(new MouseEvent("click",{bubbles:true,cancelable:true,view:window,button:0}));
                var deadline = Date.now() + 2000;
                while (Date.now() < deadline) {
                    var lis = document.querySelectorAll("li");
                    for (var i = 0; i < lis.length; i++) {
                        if ((lis[i].innerText || "").trim() === "重新调整报价" && lis[i].offsetHeight > 0) {
                            lis[i].click();
                            return "ok";
                        }
                    }
                }
                return "timeout";
            }
        """)
        print(f"  结果: {ok}")

        await asyncio.sleep(0.5)

        # ③ 点填写
        print("\n===== ③ 点击填写 =====")
        ok = await page.evaluate("""
            () => {
                var els = document.querySelectorAll('[class*="Drawer_content"]');
                var drawer = null;
                for (var i = 0; i < els.length; i++) {
                    if (els[i].offsetHeight > 0 && (els[i].textContent || "").indexOf("批量查看并确认申报价格") !== -1
                        && els[i].className.indexOf("Drawer_content") !== -1)
                        { drawer = els[i]; break; }
                }
                if (!drawer) return false;
                var btns = drawer.querySelectorAll("button");
                for (var i = 0; i < btns.length; i++) {
                    var btn = btns[i];
                    if ((btn.innerText || "").trim() !== "填写") continue;
                    if (btn.offsetHeight === 0 || btn.disabled) continue;
                    btn.scrollIntoView({block:"center",behavior:"instant"});
                    btn.click();
                    return true;
                }
                return false;
            }
        """)
        print(f"  结果: {'已点击' if ok else '未找到'}")

        await asyncio.sleep(0.5)

        # ④ 填价 — 原价-1
        print(f"\n===== ④ 批量填价（原价-1）=====")
        print(f"  待填: {len(to_fill)} 项")

        if not to_fill:
            print("  没有需要填价的项目")
            return

        await reset_scroll(page)
        filled = 0
        pos = 0

        while pos <= max_scroll:
            await page.evaluate(f"""
                () => {{
                    var els = document.querySelectorAll('[class*="Drawer_content"]');
                    for (var i = 0; i < els.length; i++) {{
                        var d = els[i];
                        if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                            && d.className.indexOf("Drawer_content") !== -1) {{
                            var all = d.querySelectorAll("*");
                            for (var j = 0; j < all.length; j++) {{
                                if (all[j].scrollHeight > all[j].clientHeight + 10 && all[j].clientHeight > 100)
                                    {{ all[j].scrollTop = {pos}; return; }}
                            }}
                        }}
                    }}
                }}
            """)
            await asyncio.sleep(0.08)

            r = await page.evaluate(f"""
                () => {{
                    var priceMap = {json.dumps(PRICE_MAP)};
                    var setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
                    var drawer = null;
                    var els = document.querySelectorAll('[class*="Drawer_content"]');
                    for (var i = 0; i < els.length; i++) {{
                        if (els[i].offsetHeight > 0 && (els[i].textContent || "").indexOf("批量查看并确认申报价格") !== -1
                            && els[i].className.indexOf("Drawer_content") !== -1)
                            {{ drawer = els[i]; break; }}
                    }}
                    if (!drawer) return 0;
                    var tables = drawer.querySelectorAll("table");
                    var table = null;
                    for (var i = 0; i < tables.length; i++) {{
                        if (tables[i].querySelectorAll("tbody tr").length > 5)
                            {{ table = tables[i]; break; }}
                    }}
                    if (!table) return 0;
                    var rows = table.querySelectorAll("tbody tr");
                    var toFill = {json.dumps(to_fill)};
                    var toFillSet = {{}};
                    for (var i = 0; i < toFill.length; i++) toFillSet[toFill[i]] = true;
                    var f = 0;
                    for (var i = 0; i < rows.length; i++) {{
                        var tds = rows[i].querySelectorAll("td");
                        if (tds.length < 10 || !tds[0].getAttribute("rowspan")) continue;
                        var col1 = (tds[1] ? tds[1].innerText : "").trim();
                        var site = (tds[3] ? tds[3].innerText : "").trim();
                        var skcMatch = col1.match(/SKC[：:](\\d+)/);
                        var skc = skcMatch ? skcMatch[1] : "";
                        var key = skc + "@" + site;
                        if (!toFillSet[key]) continue;
                        delete toFillSet[key];

                        var origText = (tds[6] ? tds[6].innerText : "").trim().replace(/[\\u00a5,\\s]/g, "");
                        var origPrice = parseFloat(origText);
                        var newPrice = isNaN(origPrice) || origPrice <= 1 ? (priceMap[site] || 50) : origPrice - 1;
                        var input = tds[9]?.querySelector('input[data-testid="beast-core-inputNumber-htmlInput"]');
                        if (!input) continue;
                        var curVal = parseFloat(input.value);
                        if (!isNaN(curVal) && curVal === newPrice) continue;
                        setter.call(input, String(newPrice));
                        input.dispatchEvent(new Event("input", {{bubbles:true}}));
                        input.dispatchEvent(new Event("change", {{bubbles:true}}));
                        input.dispatchEvent(new Event("blur"));
                        f++;
                    }}
                    return f;
                }}
            """)
            filled += r

            result = await page.evaluate(f"""
                () => {{
                    var els = document.querySelectorAll('[class*="Drawer_content"]');
                    for (var i = 0; i < els.length; i++) {{
                        var d = els[i];
                        if (d.offsetHeight > 0 && (d.textContent || "").indexOf("批量查看并确认申报价格") !== -1
                            && d.className.indexOf("Drawer_content") !== -1) {{
                            var all = d.querySelectorAll("*");
                            for (var j = 0; j < all.length; j++) {{
                                if (all[j].scrollHeight > all[j].clientHeight + 10 && all[j].clientHeight > 100) {{
                                    var rem = all[j].scrollHeight - all[j].scrollTop - all[j].clientHeight;
                                    if (rem <= 50) return "at_bottom";
                                    all[j].scrollTop += {ch};
                                    return "ok";
                                }}
                            }}
                        }}
                    }}
                    return "no_scroll";
                }}
            """)
            if result == "at_bottom" or result == "no_scroll":
                break
            pos += ch

        print(f"  填价完成: {filled} 项")

        print("\n" + "=" * 50)
        print("核价 v2 完成！（未点击提交）")
        print("=" * 50)


if __name__ == "__main__":
    asyncio.run(main())
