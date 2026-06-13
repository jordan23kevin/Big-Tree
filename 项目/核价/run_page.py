"""
跳到指定页面，用 hengjia.py 的引擎跑核价（不提交、不关抽屉）
用法: python run_page.py <页码>
"""
import asyncio, sys, os
sys.path.insert(0, os.path.dirname(__file__))

from hengjia import HengjiaEngine, CDP_URL, PRICE_MAP
from playwright.async_api import async_playwright

async def main():
    target_page = sys.argv[1] if len(sys.argv) > 1 else "2"
    
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP_URL)
        page = None
        for ctx in browser.contexts:
            for pg in ctx.pages:
                if "newon" in pg.url:
                    page = pg
                    break
            if page: break
        if not page:
            print("无页面")
            return
        
        await page.bring_to_front()
        
        # Navigate to target page
        print(f"跳到第 {target_page} 页...")
        nav = await page.evaluate(f"""
() => {{
    const items = [...document.querySelectorAll('li[class*="PGT_pagerItem"]')];
    const target = items.find(li => (li.innerText||'').trim() === '{target_page}');
    if (!target) return false;
    target.dispatchEvent(new MouseEvent('click', {{bubbles:true, cancelable:true, view:window, button:0}}));
    return true;
}}
""")
        await asyncio.sleep(2)
        for i in range(20):
            active = await page.evaluate("() => {const a=document.querySelector('li[class*=\"PGT_pagerItemActive\"]'); return a?(a.innerText||'').trim():null;}")
            if active == target_page:
                print(f"✅ 已到第 {target_page} 页")
                break
            await asyncio.sleep(0.3)
        
        # Select all
        await page.evaluate("""
() => {
    const cb = document.querySelector('thead input[type=checkbox]') ||
               document.querySelector('th input[type=checkbox]');
    const label = cb?.closest('label');
    if (label) {
        label.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, view:window, button:0}));
    }
}
""")
        await asyncio.sleep(0.5)
        
        # Check if already done
        btn_state = await page.evaluate("""
() => {
    const btn = [...document.querySelectorAll('button')]
        .find(b => (b.innerText||'').trim() === '批量查看并确认申报价格');
    return {disabled: btn ? !!btn.disabled : null};
}
""")
        print(f"按钮状态: {btn_state}")
        if btn_state.get("disabled"):
            print("本页已全部核完")
            return
        
        # Use HengjiaEngine
        engine = HengjiaEngine(page)
        engine.clear_state()
        
        ok = await engine.check_prices()
        if not ok or len(engine.checked_skus) == 0:
            print("无需要核价的项目" if ok else "核价失败")
            return
        
        ok = await engine.adjust_price()
        if not ok:
            print("调整报价失败")
            return
        
        ok = await engine.click_fill()
        if not ok:
            print("点击填写失败")
            return
        
        ok = await engine.fill_prices()
        if not ok:
            print("填价失败")
            return
        
        engine._save_state()
        print(f"\n✅ 第 {target_page} 页核价完成！抽屉开着，爸爸检查")
        print(f"   勾选: {len(engine.checked_skus)} 条 | 填价: {len(engine.priced_skus)} 条")

asyncio.run(main())
