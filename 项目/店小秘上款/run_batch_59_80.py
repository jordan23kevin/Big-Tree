"""
run_batch_59_80.py — 批量上款 DS0059 ~ DS0080（doubao v3 工业版）

规则：
- 范围：DS0059 ~ DS0080
- 跳过 DS0080（用户指定）
- 跳过无 T恤图 的 SKU
- 跳过目录不存在的 SKU
- 使用 doubao_v3 工业版上传
- 运行到 pre_publish 停止，不自动发布
"""
import sys
import os
import asyncio

# === 0. 先加 codex 目录到 sys.path ===
CODEX_DIR = r'E:\Codex\script\店小秘上款2.0'
sys.path.insert(0, CODEX_DIR)
os.chdir(CODEX_DIR)

# === 1. patch browser_ops 使用 v3 上传 ===
sys.path.insert(0, r'E:\Hermes\项目\店小秘上款')
import actions.browser_ops
from doubao_v3 import do_doubao_send_v3
actions.browser_ops.do_doubao_send = do_doubao_send_v3
print("[run_batch_59_80] 已替换 do_doubao_send → v3 工业版")

# === 3. 重置 state 只包含要跑的 SKU ===
from core.state import _load as load_state, _save as save_state

skip_skus = {'DS0080'}
keywords = ['正', '主图', 'model', 'front', 'tee', 'T恤']

def should_skip(sku):
    if sku in skip_skus:
        return True
    d = fr'D:\Semems\0AI\{sku}'
    if not os.path.isdir(d):
        return True
    for fname in os.listdir(d):
        if any(kw in fname for kw in keywords):
            return False
    return True  # 无T恤图

target_skus = [f'DS{num:04d}' for num in range(59, 81)]
to_run = [s for s in target_skus if not should_skip(s)]
print(f"\n要跑的 SKU: {to_run}")
print(f"共 {len(to_run)} 个")

# 重置 state
state = load_state()
state['skus'] = {}
for sku in to_run:
    state['skus'][sku] = {'steps': {}, 'status': 'pending'}
save_state(state)
print(f"State 已重置，共 {len(to_run)} 个 SKU")

# === 4. 逐个运行 ===
from core.workflow import process_sku_async

async def run_all():
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        browser = await pw.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else None
        if not ctx:
            print("❌ 无浏览器上下文")
            return
        print(f"已连接 CDP，共 {len(ctx.pages)} 个页面")

        # 找豆包页面
        doubao = None
        for pg in ctx.pages:
            if 'doubao.com/chat' in pg.url:
                doubao = pg
                print(f"找到豆包页: {pg.url[:60]}")
                break

        if not doubao:
            print("❌ 未找到豆包页面")
            return

        success = 0
        failed = 0

        for i, sku in enumerate(to_run):
            print(f"\n{'='*50}")
            print(f"[{i+1}/{len(to_run)}] === {sku} ===")
            print(f"{'='*50}")

            try:
                await process_sku_async(sku, ctx, doubao)
                print(f"✅ {sku} 完成（pre_publish 已停，请手动发布）")
                success += 1
            except Exception as e:
                print(f"❌ {sku} 失败: {e}")
                failed += 1
                # 清理旧 quoteEdit 页面
                for pg in ctx.pages:
                    if 'quoteEdit' in pg.url:
                        try:
                            await pg.close()
                        except Exception:
                            pass

            # 两 SKU 之间休息一下
            await asyncio.sleep(1)

        print(f"\n{'='*50}")
        print(f"批量完成！成功: {success}, 失败: {failed}")
        print(f"{'='*50}")

        await browser.close()

if __name__ == '__main__':
    asyncio.run(run_all())
