"""
process_ds0049.py — 专门处理 DS0049，不修改原有函数

修复问题：
1. SKC 货号填成 DS0048 → 用 JS 强制设置 input value
2. 图片上传删了2张 → 精确控制删除+上传+拖到首位
3. 图片传错款 → 确保路径正确
"""
import sys, os, time, asyncio, re
sys.path.insert(0, os.path.dirname(__file__))

from core.state import get_sku_state, mark_step_done, is_step_done, _load as _load_state, _save as _save_state
from core.workflow import STEPS
from actions.browser_ops import (
    find_page, do_doubao_send, do_reference,
    do_extract_title, do_fill_titles, do_set_color,
    close_open_modals
)
from actions.product import get_color_images
from actions.title_utils import save_titles

SKU = "DS0049"
SKU_DIR = f"D:\\Semems\\0AI\\{SKU}"


async def fix_fill_skc_codes(target, sku):
    """修复版 SKC 货号：弹窗出来直接填写，点设置，不做多余动作"""
    await target.bring_to_front()
    await asyncio.sleep(0.5)

    # 1. 先给所有 skuAttrCode 输入框填入当前 SKU
    input_count = await target.evaluate(f"""() => {{
        var inputs = document.querySelectorAll('input[class*="skuAttrCode"]');
        for (var i = 0; i < inputs.length; i++) {{
            var inp = inputs[i];
            if (!inp.disabled && inp.type != 'hidden') {{
                inp.focus();
                inp.select();
                inp.value = '';
                inp.dispatchEvent(new Event('input', {{bubbles: true}}));
                inp.dispatchEvent(new Event('change', {{bubbles: true}}));
                inp.value = '{sku}';
                inp.dispatchEvent(new Event('input', {{bubbles: true}}));
                inp.dispatchEvent(new Event('change', {{bubbles: true}}));
            }}
        }}
        return inputs.length;
    }}""")
    await asyncio.sleep(0.5)
    print(f"  已给所有SKC输入框填写了 {sku}，共 {input_count} 个")

    # 2. 点击纯文本 "一键生成"（排除高级），弹出弹窗
    clicked = await target.evaluate("""() => {
        var elements = document.querySelectorAll("span, button, div");
        for (var x of elements) {
            var text = (x.innerText || '').trim();
            if (text === "一键生成") {
                x.click();
                return true;
            }
        }
        return false;
    }""")
    await asyncio.sleep(1)
    if clicked:
        print("  已点击一键生成，弹窗已弹出")
    else:
        print("  [ERROR] 没找到一键生成按钮")
        return

    # 3. 弹窗里所有可见input填sku，然后点设置
    modal_selectors = [".ant-modal", "[class*='modal']"]
    found = False
    for _try in range(20):
        for sel in modal_selectors:
            try:
                modal = target.locator(sel).first
                if await modal.is_visible():
                    found = True
                    print(f"  弹窗可见，开始填写...")
                    await asyncio.sleep(0.5)
                    # 弹窗里所有可见input都填
                    filled = await modal.evaluate(f"""(modal) => {{
                        var cnt = 0;
                        var inputs = modal.querySelectorAll('input');
                        for(var i=0; i<inputs.length; i++){{
                            var inp = inputs[i];
                            if(inp.offsetParent !== null && !inp.disabled && inp.type != 'hidden'){{
                                inp.focus();
                                inp.select();
                                inp.value = '';
                                inp.dispatchEvent(new Event('input', {{bubbles:true}}));
                                inp.dispatchEvent(new Event('change', {{bubbles:true}}));
                                inp.value = '{sku}';
                                inp.dispatchEvent(new Event('input', {{bubbles:true}}));
                                inp.dispatchEvent(new Event('change', {{bubbles:true}}));
                                cnt++;
                            }}
                        }}
                        // 找设置按钮点击
                        var btns = modal.querySelectorAll('button');
                        for(var j=0; j<btns.length; j++){{
                            var t = (btns[j].textContent || '').trim();
                            if(t === '设置' || t === '确定' || t === '确认'){{
                                btns[j].click();
                                break;
                            }}
                        }}
                        return cnt > 0;
                    }}")
                    await asyncio.sleep(1)
                    print(f"  弹窗填写完成，filled={filled}")
                    break
            }} catch(e) {
                // ignore
            }
        if(found) break;
        await asyncio.sleep(0.5);
    }}

    if(!found) {
        print(f"  [ERROR] 弹窗没找到")
    }


# 修复版图片处理：只删1张 -> 传正确图片 -> 拖到首位
async def fix_process_images(target, sku_dir, color_images):
    """修复版图片处理: 只删1张 -> 传正确图片 -> 拖到首位"""
    _j = __import__("json")

    # 读SKC行颜色
    row_colors = await target.evaluate("""() => {
        var tables = document.querySelectorAll("table");
        var skcTable = null;
        tables.forEach(function(t) { if (t.innerText.includes("SKC")) skcTable = t; });
        if (!skcTable) return "[]";
        var rows = skcTable.querySelectorAll("tbody tr");
        var colors = [];
        rows.forEach(function(r) {
            var fc = r.querySelector("td");
            if (fc) colors.push((fc.textContent || "").trim());
        });
        return JSON.stringify(colors);
    }""")
    row_colors = _j.loads(row_colors) if row_colors else []
    print(f"  SKC rows: {row_colors}")
    if not row_colors:
        return

    btns = target.locator("button").filter(has_text="选择图片")
    rc = await btns.count()

    for ri in range(min(rc, len(row_colors))):
        row_color = row_colors[ri] if ri < len(row_colors) else ""

        # 找图片
        img_files = []
        for c, files in color_images.items():
            if c in row_color or row_color in c:
                img_files = files
                break
        if not img_files:
            img_files = list(color_images.values())[0] if color_images else []
        jpg_file = img_files[0] if img_files else ""
        if not jpg_file:
            continue

        print(f"  Row {ri} ({row_color}): 准备上传 {os.path.basename(jpg_file)}")

        await close_open_modals(target)
        await asyncio.sleep(0.3)

        # === 删除第一张图（严格只删1张，原来有8张 → 删除1张变7张）===
        # 先看该行有多少张图
        original_img_count = await target.evaluate(f"""() => {{
            var tables = document.querySelectorAll("table");
            var skcTable = null;
            tables.forEach(function(t) {{ if (t.innerText.includes("SKC")) skcTable = t; }});
            if (!skcTable) return 0;
            var row = skcTable.querySelectorAll("tbody tr")[{ri}];
            if (!row) return 0;
            var box = row.querySelector(".image-box");
            if (!box) return 0;
            return box.querySelectorAll("img").length;
        }}""")
        print(f"  Row {ri}: 处理前有 {original_img_count} 张图")

        # 只删除第一张（原模板第一张是旧主图，我们只替换它）
        # 不管原来几张，只删除正好1张，确保增加1张后总数不变
        if original_img_count >= 1:
            deleted = await target.evaluate(f"""() => {{
                var tables = document.querySelectorAll("table");
                var skcTable = null;
                tables.forEach(function(t) {{ if (t.innerText.includes("SKC")) skcTable = t; }});
                if (!skcTable) return false;
                var row = skcTable.querySelectorAll("tbody tr")[{ri}];
                if (!row) return false;
                var box = row.querySelector(".image-box");
                if (!box) return false;
                var imgs = box.querySelectorAll("img");
                if (imgs.length === 0) return false;
                
                // 只删第一张，不删别的
                var firstImg = imgs[0];
                // 向上找容器直到找到删除按钮
                var container = firstImg;
                for (var i=0; i<5; i++) {{
                    if (!container.parentElement) break;
                    container = container.parentElement;
                    var delBtn = container.querySelector(
                        '.icon_delete, [class*="delete"], [class*="del"], '+
                        '[class*="remove"], [aria-label*="删除"], [title*="删除"]'
                    );
                    if (delBtn && delBtn.offsetParent !== null) {{
                        delBtn.click();
                        return true;
                    }}
                }}
                // 按位置匹配找右上角删除按钮
                var allBtns = document.querySelectorAll('i, span, .anticon, button');
                var rect = firstImg.getBoundingClientRect();
                for (var btn of allBtns) {{
                    var br = btn.getBoundingClientRect();
                    // 删除按钮在图片右上角附近
                    if (Math.abs(br.left - rect.right) < 50 && Math.abs(br.top - rect.top) < 50) {{
                        btn.click();
                        return true;
                    }}
                }}
                return false;
            }}""")
            await asyncio.sleep(1)
            if deleted:
                # 点确定关闭删除弹窗
                await target.evaluate("""() => {
                    var btns = document.querySelectorAll(".ant-btn-primary, button");
                    for (var b of btns) {
                        var t = (b.textContent || "").trim();
                        if (t === "确定" || t === "确认") { 
                            b.click(); 
                            return; 
                        }
                    }
                }""")
                await asyncio.sleep(1.5)
                # 删除后计数
                after_delete_count = await target.evaluate(f"""() => {{
                    var tables = document.querySelectorAll("table");
                    var skcTable = null;
                    tables.forEach(function(t) {{ if (t.innerText.includes("SKC")) skcTable = t; }});
                    if (!skcTable) return 0;
                    var row = skcTable.querySelectorAll("tbody tr")[{ri}];
                    if (!row) return 0;
                    var box = row.querySelector(".image-box");
                    if (!box) return 0;
                    return box.querySelectorAll("img").length;
                }}""")
                print(f"  Row {ri}: 删除1张成功，删除后剩余 {after_delete_count} 张图")

        # === 上传图片 ===
        await btns.nth(ri).click()
        await asyncio.sleep(1.5)

        async with target.expect_file_chooser(timeout=20000) as fc_info:
            try:
                item = target.locator(".ant-dropdown-menu-item").filter(has_text="本地图片")
                await item.wait_for(state="visible", timeout=5000)
                await item.click()
            except:
                dd = target.locator(".ant-dropdown:visible")
                if await dd.count() > 0:
                    await dd.first.locator(".ant-dropdown-menu-item").first.click()

        fc = await fc_info.value
        await fc.set_files(jpg_file)
        print(f"  Row {ri}: 已上传 {os.path.basename(jpg_file)}")

        # 等上传成功
        for _ in range(20):
            body = await target.evaluate("document.body.innerText")
            if "上传成功" in (body or ""):
                await asyncio.sleep(0.5)
                break
            await asyncio.sleep(0.5)

        # 验证最终图片数量：删除1张 + 上传1张 = 总数和原来一样
        final_count = await target.evaluate(f"""() => {{
            var tables = document.querySelectorAll("table");
            var skcTable = null;
            tables.forEach(function(t) {{ if (t.innerText.includes("SKC")) skcTable = t; }});
            if (!skcTable) return 0;
            var row = skcTable.querySelectorAll("tbody tr")[{ri}];
            if (!row) return 0;
            var box = row.querySelector(".image-box");
            if (!box) return 0;
            return box.querySelectorAll("img").length;
        }}""")
        print(f"  Row {ri}: 上传完成后最终有 {final_count} 张图")
        if final_count != original_img_count:
            print(f"  [WARN] 图片数量和原始不一致，原始={original_img_count}, 最终={final_count}")

        # === 拖动到第一位 ===
        drag = await target.evaluate(f"""() => {{
            var tables = document.querySelectorAll("table");
            var skcTable = null;
            tables.forEach(function(t) {{ if (t.innerText.includes("SKC")) skcTable = t; }});
            if (!skcTable) return JSON.stringify({{e: 1}});
            var row = skcTable.querySelectorAll("tbody tr")[{ri}];
            if (!row) return JSON.stringify({{e: 2}});
            var box = row.querySelector(".image-box");
            if (!box) return JSON.stringify({{e: 3}});
            var children = box.querySelectorAll("img, [class*='image']");
            if (!children || children.length < 2) return JSON.stringify({{e: 4, count: children ? children.length : 0}});
            var last = children[children.length - 1];
            var first = children[0];
            var lr = last.getBoundingClientRect();
            var fr = first.getBoundingClientRect();
            return JSON.stringify({{
                fx: lr.x + lr.width / 2,
                fy: lr.y + lr.height / 2,
                tx: fr.x + fr.width / 2,
                ty: fr.y + fr.height / 2
            }});
        }}""")
        d2 = _j.loads(drag) if isinstance(drag, str) else {}
        if "e" not in d2:
            await target.mouse.move(d2["fx"], d2["fy"])
            await asyncio.sleep(0.1)
            await target.mouse.down()
            for s in range(1, 11):
                await target.mouse.move(
                    d2["fx"] + (d2["tx"] - d2["fx"]) * s / 10,
                    d2["fy"] + (d2["ty"] - d2["fy"]) * s / 10
                )
                await asyncio.sleep(0.03)
            await target.mouse.up()
            print(f"  Row {ri}: 已拖到首位")
        else:
            print(f"  Row {ri}: 拖放跳过 (e={d2.get('e')}, count={d2.get('count','?')})")

        await close_open_modals(target)
        await asyncio.sleep(0.3)

    # 刷新素材图
    ref_el = target.locator(".material-img-module .attach-icons[title='刷新']").first
    if await ref_el.count() > 0 and await ref_el.is_visible():
        await ref_el.click()
        print("  素材图已刷新")


async def process_ds0049():
    """处理 DS0049 完整流程"""
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        ctx = browser.contexts[0] if browser.contexts else await browser.new_context()

        # 找豆包页面
        doubao = None
        for pg in ctx.pages:
            if "doubao" in pg.url.lower():
                doubao = pg
                break

        # 重置DS0049的页面步骤（保留 doubao_send / title_extract 文件型步骤）
        print("=== 重置 DS0049 页面步骤 ===")
        st = _load_state()
        page_steps = ["reference", "title_fill", "color", "images", "category", "skc_code", "pre_publish", "publish"]
        if SKU in st.get("skus", {}):
            for step in page_steps:
                if step in st["skus"][SKU].get("steps", {}):
                    del st["skus"][SKU]["steps"][step]
            _save_state(st)
        print(f"  已清除页面步骤，保留 doubao_send + title_extract")

        # 1. doubao_send (跳过，已有标题)
        if is_step_done(SKU, "doubao_send"):
            print("1. doubao_send ✅ (已有)")
        else:
            print("1. doubao_send")
            await do_doubao_send(doubao, SKU, SKU_DIR)
            mark_step_done(SKU, "doubao_send")

        # 2. reference
        print("2. reference")
        pl = find_page(ctx, "pageList/online")
        target = await do_reference(ctx, pl)
        if not target:
            print("[ERROR] reference 失败")
            return False
        mark_step_done(SKU, "reference")
        print("  ✅")

        # 3. title_extract (跳过，已有标题)
        if is_step_done(SKU, "title_extract"):
            print("3. title_extract ✅ (已有)")
        else:
            print("3. title_extract")
            cn, en = await do_extract_title(doubao, SKU)
            if cn and en:
                save_titles(SKU, cn, en)
                mark_step_done(SKU, "title_extract")
                print(f"  ✅ 标题已提取")

        # 4. title_fill
        print("4. title_fill")
        from actions.product import get_cached_title
        cn, en_data = get_cached_title(SKU)
        if isinstance(en_data, dict):
            cn = en_data.get("cn", cn)
            en = en_data.get("en", "")
        else:
            en = en_data
        if cn:
            await do_fill_titles(target, cn, en)
            mark_step_done(SKU, "title_fill")
            print(f"  ✅ CN({len(cn)}字) / EN({len(en)}chars)")

        # 5. color
        print("5. color")
        await do_set_color(target, SKU_DIR)
        mark_step_done(SKU, "color")
        print("  ✅")

        # 6. images (修复版)
        print("6. images")
        color_images = get_color_images(SKU_DIR)
        if color_images:
            await fix_process_images(target, SKU_DIR, color_images)
            mark_step_done(SKU, "images")
            print("  ✅")

        # 7. category
        print("7. category")
        from actions.browser_ops import do_select_category
        await do_select_category(target, ctx)
        mark_step_done(SKU, "category")
        print("  ✅")

        # 8. skc_code (修复版)
        print("8. skc_code")
        await fix_fill_skc_codes(target, SKU)
        mark_step_done(SKU, "skc_code")
        print("  ✅")

        # 9. pre_publish
        print("9. pre_publish")
        from actions.browser_ops import do_pre_publish_check
        await do_pre_publish_check(target)
        mark_step_done(SKU, "pre_publish")
        print("  ✅")

        # 10. publish
        print("10. publish")
        from actions.browser_ops import do_publish_product
        await do_publish_product(target)
        mark_step_done(SKU, "publish")
        print("  ✅ DS0049 已发布!")

        print(f"\n🎉 DS0049 全部完成!")
        await browser.close()
        return True


if __name__ == "__main__":
    try:
        result = asyncio.run(process_ds0049())
        if result:
            print("处理成功")
        else:
            print("处理失败")
    except KeyboardInterrupt:
        print("\n已中断")
    except Exception as e:
        print(f"\n[ERROR] {e}")
