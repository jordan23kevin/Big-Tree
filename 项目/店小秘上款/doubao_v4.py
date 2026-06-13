"""
doubao_v4.py — 工业级 Doubao 上传模块（自适应DOM版 v4）

核心思想：不依赖固定 class 名，基于结构特征（blob img）自动适配。
豆包改版也不崩。

v3 → v4 差异：
- ❌ 依赖 class（.upload-preview, .preview-item）
- ✅ 用 blob: 图片结构特征自适应
- ❌ 用 % 文字检测上传完成
- ✅ 用 blob 图片数量 + 稳定性检测
- ❌ 固定选择器清空
- ✅ 自适应找祖先容器 + hover 找删除按钮
"""

import asyncio
import os
import time


# ============================================================
# 一、自动识别图片容器（核心）
# ============================================================
async def find_upload_container(page):
    """自动寻找图片预览容器（基于 img[src^=blob:]）"""
    handle = await page.evaluate_handle("""
    () => {
        const imgs = Array.from(document.querySelectorAll("img"))
            .filter(img => img.src && img.src.startsWith("blob:"));

        if (imgs.length === 0) return null;

        // 向上找共同父容器
        let parent = imgs[0].parentElement;
        for (let i = 0; i < 5 && parent; i++) {
            if (parent.children.length >= imgs.length) {
                return parent;
            }
            parent = parent.parentElement;
        }
        return imgs[0].parentElement;
    }
    """)
    return handle


# ============================================================
# 二、获取所有图片 item（自适应）
# ============================================================
async def get_image_items(page):
    """获取所有上传图片节点（不依赖 class）"""
    return page.locator("img[src^='blob:']")


# ============================================================
# 三、清空旧图（自适应删除按钮）
# ============================================================
async def clear_doubao_uploads(page):
    """自适应清空豆包已上传图片，不依赖固定 class 名"""
    items = page.locator("img[src^='blob:']")
    count = await items.count()

    if count == 0:
        return True

    for i in range(count):
        try:
            img = items.nth(i)
            # 向上找 clickable 区域
            container = img.locator("xpath=ancestor::*[self::div or self::span][1]")
            await container.hover()

            # 尝试常见删除按钮
            delete_btn = container.locator(
                "button, [class*=delete], [class*=close], svg"
            )
            if await delete_btn.count() > 0:
                await delete_btn.first.click()
                await page.wait_for_timeout(150)
        except Exception:
            pass

    remain = await page.locator("img[src^='blob:']").count()
    if remain > 0:
        print(f"  [doubao_v4] WARNING: {remain} images remain after clear")
    return remain == 0


# ============================================================
# 四、上传完成检测（终极版：blob 图片数量 + 稳定性）
# ============================================================
async def wait_upload_complete(page, expect_count, container=None, timeout=5):
    """
    检测上传完成：不用 class，不用 %，用 blob 图片数量 + 稳定性。
    可指定 container 只数上传区域内的 blob，不算聊天历史。
    """
    start = time.time()
    last_count = -1
    stable_rounds = 0

    while True:
        if container:
            # 只数上传容器内的 blob
            count = await container.evaluate(
                "el => el.querySelectorAll(\"img[src^='blob:']\").length"
            )
        else:
            count = await page.locator("img[src^='blob:']").count()

        if count == expect_count:
            if count == last_count:
                stable_rounds += 1
            else:
                stable_rounds = 0

            if stable_rounds >= 2:
                print(f"  [doubao_v4] Upload complete ({count}/{expect_count} images)")
                return True

        last_count = count

        if time.time() - start > timeout:
            print(f"  [doubao_v4] WARNING: upload timeout after {timeout}s (got {count}/{expect_count})")
            return False

        await page.wait_for_timeout(100)


# ============================================================
# 五、校验（自适应）
# ============================================================
async def verify_upload(page, expect_count):
    """自适应校验上传数量"""
    for _ in range(30):
        count = await page.locator("img[src^='blob:']").count()
        if count == expect_count:
            return True
        await page.wait_for_timeout(200)
    return False


# ============================================================
# 六、上传图片（set_input_files）
# ============================================================
async def upload_image_doubao(page, file_path):
    """用 set_input_files 上传"""
    inp = page.locator("input[type=file]").first
    await inp.set_input_files(file_path)


# ============================================================
# 七、主流程（v4版）
# ============================================================
async def do_doubao_send_v4(doubao, sku: str, sku_dir: str, prompt_path: str = None):
    """工业级自适应上传流程（替代 v3，不依赖固定 class 名）"""

    # 1. 读取图片（只传 T 恤图，不传素材图）
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    files = [
        os.path.join(sku_dir, f) for f in os.listdir(sku_dir)
        if os.path.splitext(f)[1].lower() in img_exts
        and any(kw in f for kw in ("正", "背"))  # 只传T恤图（含正/背字），不传素材png
    ]
    if not files:
        print(f"  [doubao_v4] No image files found in {sku_dir}")
        return

    # 2. 切换豆包页面
    await doubao.bring_to_front()

    # 3. 清空旧图（自适应）
    ok = await clear_doubao_uploads(doubao)
    if ok:
        print(f"  [doubao_v4] Upload area cleared for {sku}")
    else:
        print(f"  [doubao_v4] WARNING: may not be fully cleared for {sku}")

    # 4. 上传
    inp = doubao.locator("input[type=file]").first
    for f in files:
        await inp.set_input_files(f)
        await doubao.wait_for_timeout(200)

    # 5. 找上传容器（只数容器内的 blob，不算聊天历史）
    upload_area = await find_upload_container(doubao)

    # 6. 等待上传完成
    ok = await wait_upload_complete(doubao, len(files), container=upload_area)
    if not ok:
        # 超时未完成 → 再等一轮（5s）并重试上传
        print(f"  [doubao_v4] Upload timeout, retry...", flush=True)
        await doubao.wait_for_timeout(1000)
        # 清空再重传
        await clear_doubao_uploads(doubao)
        for f in files:
            await inp.set_input_files(f)
            await doubao.wait_for_timeout(200)
        upload_area = await find_upload_container(doubao)
        ok = await wait_upload_complete(doubao, len(files), container=upload_area)
    print(f"  [doubao_v4] Upload {'OK' if ok else 'TIMEOUT'} for {sku}", flush=True)

    # 7. 读取提示词 + 替换 SKU 占位符
    if prompt_path is None:
        prompt_path = "D:\\Semems\\0AI\\doubao-temu-title-prompt.md"
    pt = open(prompt_path, "r", encoding="utf-8").read()
    pt = pt.replace("<SKU>", sku)

    # 8. 填入提示词并发送（不等待，立即切回店小秘）
    ta = doubao.locator("textarea").first
    if await ta.count() > 0:
        await ta.fill(pt)
        await ta.press("Enter")
        print(f"  [doubao_v4] Prompt sent for {sku}")


# ============================================================
# 八、兼容 v3 接口（方便替换）
# ============================================================
do_doubao_send_v3 = do_doubao_send_v4
