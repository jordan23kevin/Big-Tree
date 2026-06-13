"""跑 DS0081~DS0111（v3 doubao 上传）"""
import sys, os, asyncio

CODEX_DIR = r'E:\Codex\script\店小秘上款2.0'
sys.path.insert(0, CODEX_DIR)
sys.path.insert(0, r'E:\Hermes\项目\店小秘上款')
os.chdir(CODEX_DIR)

# Patch v3
import actions.browser_ops
from doubao_v3 import do_doubao_send_v3
actions.browser_ops.do_doubao_send = do_doubao_send_v3
print('[v3 patched]')

from core.workflow import process_sku_async
from core.state import _load as load_state

state = load_state()
to_run = [s for s in state.get('skus', {}).keys() if state['skus'][s]['status'] == 'pending']
print(f'待跑 SKU: {to_run}')
print(f'共 {len(to_run)} 个')

async def run():
    from playwright.async_api import async_playwright
    from actions.browser_ops import find_page

    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp('http://127.0.0.1:9222')
        ctx = browser.contexts[0]
        print(f'CDP 已连接，{len(ctx.pages)} 个页面')

        doubao = None
        for pg in ctx.pages:
            if 'doubao.com/chat' in pg.url:
                doubao = pg
                print(f'豆包页: {pg.url[:60]}')
                break
        if not doubao:
            print('❌ 没找到豆包页')
            return

        ok = 0
        fail = 0
        for i, sku in enumerate(to_run):
            print(f'\n{"="*40}\n[{i+1}/{len(to_run)}] {sku}\n{"="*40}')
            try:
                await process_sku_async(sku, ctx, doubao)
                print(f'✅ {sku} 完成')
                ok += 1
            except Exception as e:
                print(f'❌ {sku} 失败: {e}')
                fail += 1
            await asyncio.sleep(1)

        print(f'\n完成！成功 {ok} / 失败 {fail}')
        await browser.close()

asyncio.run(run())
