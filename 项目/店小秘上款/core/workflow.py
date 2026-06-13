"""workflow.py - DS SKU 工作流（纯编排层 + 异步）

所有步骤共享一个 Playwright 会话，避免重复连接。
"""
import sys, os, time, asyncio
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from core.state import mark_step_done, is_step_done, _load as load_state, _save as save_state
from actions.product import title_exists, read_title
from actions.title_utils import save_titles
from actions.utils import setup_logger


STEPS = [
    "doubao_send", "reference", "title_extract", "title_fill",
    "color", "images", "category", "skc_code", "pre_publish", "publish"
]


async def process_sku_async(sku: str, browser, doubao=None, logger=None):
    """异步处理单个 SKU（共享 browser 会话）。"""
    from actions.product import get_tshirt_images
    from actions.browser_ops import (
        find_page, do_doubao_send, do_reference,
        do_extract_title, do_fill_titles, do_set_color,
        do_process_images
    )
    
    if logger is None:
        logger = setup_logger("workflow")
    
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    print(f"\n=== {sku} ===")
    
    # 关闭已有弹窗
    from actions.browser_ops import close_open_modals
    for pg in browser.pages:
        await close_open_modals(pg)
    await asyncio.sleep(0.5)

    # 关闭上一 SKU 遗留的 add/quoteEdit/online 页面（保留豆包和管理员页面）
    # 先找有没有已存在的 quoteEdit，保留它，只关其他的
    existing_target = find_page(browser, "quoteEdit")
    for pg in browser.pages:
        if "popTemu/" in pg.url and "pageList" not in pg.url:
            # 如果不是已存在的目标编辑页，才关闭
            if existing_target is None or pg != existing_target:
                try: await pg.close()
                except: pass
    # Find pages
    pl = find_page(browser, "pageList/online")
    
    # 1. doubao_send --- 先发豆包，不等回复，后台生成标题
    if title_exists(sku):
        mark_step_done(sku, "doubao_send")
    elif doubao:
        print("  doubao_send")
        await do_doubao_send(doubao, sku, sku_dir)
        mark_step_done(sku, "doubao_send")

    # 2. reference --- 引用 IN01 进入编辑页
    target = None
    if not is_step_done(sku, "reference"):
        print("  reference")
        target = await do_reference(browser, pl)
        if target:
            mark_step_done(sku, "reference")
        else:
            logger.error("Reference failed")
            return False
    else:
        # reference already done, check if we still have the quoteEdit page
        from actions.browser_ops import find_page
        target = find_page(browser, "quoteEdit")
        if not target:
            # page not found, probably closed, need to re-do reference
            print("  [WARN] quoteEdit page not found, re-do reference from scratch")
            # Remove reference from done steps
            data = load_state()
            del data['skus'][sku]['steps']['reference']
            save_state(data)
            print("  reference")
            target = await do_reference(browser, pl)
            if target:
                mark_step_done(sku, "reference")
            else:
                logger.error("Re-do reference failed")
                return False

    # 3. title_extract --- 回到豆包提取标题（先填标题再操作页面）
    if title_exists(sku):
        mark_step_done(sku, "title_extract")
    elif doubao:
        print("  title_extract")
        cn, en = await do_extract_title(doubao, sku)
        if cn and len(cn) > 50:
            save_titles(sku, cn, en)
            mark_step_done(sku, "title_extract")
        else:
            # 重试一次（可能是豆包还没回复完）
            logger.warning(f"Title extraction failed for {sku}, retrying...")
            await asyncio.sleep(5)
            cn, en = await do_extract_title(doubao, sku)
            if cn and len(cn) > 50:
                save_titles(sku, cn, en)
                mark_step_done(sku, "title_extract")
            else:
                logger.error(f"Title extraction failed for {sku} after retry")
                return False

    # 4. title_fill --- 填入标题
    if not is_step_done(sku, "title_fill") and target:
        from actions.product import get_cached_title
        cn, en = get_cached_title(sku)
        if cn:
            print("  title_fill")
            from actions.browser_ops import do_fill_titles
            await do_fill_titles(target, cn, en)
            mark_step_done(sku, "title_fill")

    # 5. color
    if not is_step_done(sku, "color") and target:
        print("  color")
        await do_set_color(target, sku_dir)
        mark_step_done(sku, "color")

    # 6. images
    if not is_step_done(sku, "images") and target:
        from actions.product import get_color_images
        color_images = get_color_images(sku_dir)
        if color_images:
            print("  images")
            await do_process_images(target, sku_dir, color_images)
            mark_step_done(sku, "images")

    # 7. category
    if not is_step_done(sku, "category") and target:
        print("  category")
        from actions.browser_ops import do_select_category
        await do_select_category(target, browser)
        mark_step_done(sku, "category")

    # 8. skc_code
    if not is_step_done(sku, "skc_code") and target:
        print("  skc_code")
        from actions.browser_ops import do_fill_skc_codes
        await do_fill_skc_codes(target, sku)
        mark_step_done(sku, "skc_code")

    # 9. pre_publish --- 发布前检查（滚动到底部确认）
    if not is_step_done(sku, "pre_publish") and target:
        print("  pre_publish")
        from actions.browser_ops import do_pre_publish_check
        await do_pre_publish_check(target)
        mark_step_done(sku, "pre_publish")

    # 10. publish --- 点击发布按钮，完成上款
    if not is_step_done(sku, "publish") and target:
        print("  publish")
        from actions.browser_ops import do_publish_product
        await do_publish_product(target)
        mark_step_done(sku, "publish")
        print(f"  [OK] {sku} 已发布")

    print(f"=== {sku} Done ===")
    return True
    
    
    print(f"=== {sku} Done ===")
    return True


def process_sku(sku: str, logger=None) -> bool:
    """同步入口。"""
    from playwright.async_api import async_playwright
    
    async def run():
        async with async_playwright() as p:
            browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            ctx = browser.contexts[0] if browser.contexts else None
            if not ctx:
                return False
            
            doubao = None
            for pg in ctx.pages:
                if "doubao" in pg.url.lower() and "chat" in pg.url:
                    doubao = pg; break
            
            result = await process_sku_async(sku, ctx, doubao, logger)
            await browser.close()
            return result
    
    try:
        return asyncio.run(run())
    except Exception as e:
        if logger:
            logger.error(f"process_sku error: {e}")
        print(f"  Error: {e}")
        return False


def run():
    from core.scheduler import run_scheduler
    run_scheduler()


if __name__ == "__main__":
    run()
