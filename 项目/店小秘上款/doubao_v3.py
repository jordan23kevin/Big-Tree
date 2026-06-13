"""
doubao_v3.py — 工业级 Doubao 上传模块（Playwright v3）

完全替换原 do_doubao_send，解决三个问题：
1. ✅ UI 层面逐张删除旧图片（不用 set_input_files([])）
2. ✅ set_input_files 上传（原方案已验证可用）
3. ⚠️ verify_upload 非阻塞（只打warn，不抛异常）
"""

import asyncio
import os


async def clear_doubao_uploads(page):
    """强制清空豆包已上传图片（UI层面删除，不依赖 input）"""
    for _ in range(10):
        delete_btns = page.locator(
            '.upload-preview .delete, .image-item .close, .preview-item .remove'
        )
        count = await delete_btns.count()
        if count == 0:
            break
        for i in range(count):
            try:
                btn = delete_btns.nth(i)
                await btn.click(timeout=1000)
                await page.wait_for_timeout(100)
            except Exception:
                pass
    remain = await page.locator(
        '.upload-preview img, .preview-item img'
    ).count()
    return remain == 0


async def upload_image_doubao(page, file_path):
    """用 set_input_files 上传（原方案已验证可用）"""
    inp = page.locator("input[type=file]").first
    await inp.set_input_files(file_path)


async def verify_upload(page, expect_count=1):
    """确认上传数量（非阻塞，selectors 可能不准）"""
    locator = page.locator('.upload-preview img, .preview-item img')
    for _ in range(20):
        count = await locator.count()
        if count == expect_count:
            return True
        await page.wait_for_timeout(200)
    return False


async def do_doubao_send_v3(doubao, sku: str, sku_dir: str, prompt_path: str = None):
    """工业级稳定上传流程（替代原 do_doubao_send）"""
    # 1. 读取图片
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    files = [
        os.path.join(sku_dir, f) for f in os.listdir(sku_dir)
        if os.path.splitext(f)[1].lower() in img_exts
    ]
    if not files:
        print(f"  [doubao_v3] No image files found in {sku_dir}")
        return

    # 2. 切换豆包页面
    await doubao.bring_to_front()
    await asyncio.sleep(0.5)

    # 2a. 强制清空遗留图片（UI 层面删除）
    ok = await clear_doubao_uploads(doubao)
    if not ok:
        print(f"  [doubao_v3] WARNING: Upload area may not be fully cleared for {sku}")
    else:
        print(f"  [doubao_v3] Upload area cleared for {sku}")

    # 2b. 上传新图片（set_input_files）
    await upload_image_doubao(doubao, files[0])
    for f in files[1:]:
        await asyncio.sleep(1)
        await upload_image_doubao(doubao, f)

    # 2c. 校验上传结果（非阻塞）
    ok = await verify_upload(doubao, len(files))
    if not ok:
        print(f"  [doubao_v3] WARNING: verify_upload count mismatch for {sku}, continuing anyway")

    # 等待上传完成（固定短等待10秒）
    await asyncio.sleep(10)
    # 再检测一下上传区域内是否有残留进度（限 upload-preview 内）
    has_pct = await doubao.evaluate(
        """() => {
            var area = document.querySelector('.upload-preview');
            if (!area) return false;
            return /\\d+\\s*%/.test(area.textContent || "");
        }"""
    )
    if has_pct:
        # 还有进度，最多再等5秒
        for _ in range(5):
            await asyncio.sleep(1)
            still = await doubao.evaluate(
                """() => {
                    var area = document.querySelector('.upload-preview');
                    if (!area) return false;
                    return /\\d+\\s*%/.test(area.textContent || "");
                }"""
            )
            if not still:
                break
    print(f"  [doubao_v3] Upload wait done for {sku}")

    # 3. 读取提示词 + 替换 SKU 占位符
    if prompt_path is None:
        prompt_path = "D:\\Semems\\0AI\\doubao-temu-title-prompt.md"
    pt = open(prompt_path, "r", encoding="utf-8").read()
    pt = pt.replace("<SKU>", sku)

    # 4. 记录当前页面长度
    before_len = len(
        await doubao.evaluate("document.body.innerText") or ""
    )

    # 5. 填入提示词并发送
    ta = doubao.locator("textarea").first
    if await ta.count() > 0:
        await ta.fill(pt)
        await asyncio.sleep(0.3)
        await ta.press("Enter")
        try:
            await doubao.evaluate(
                f"document.body.dataset.doubaoBeforeLen='{before_len}'"
            )
        except Exception:
            pass
        print(f"  [doubao_v3] Sent for {sku}")
