"""
续跑剩余 SKU（DS0041, DS0045-DS0058）

关键修复：页面关闭后之前编辑内容不保存，必须从 reference 重新开编辑页。
对部分完成的 SKU：重置所有页面相关步骤（reference 及之后），保留文件型步骤（doubao_send, title_extract）。
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))

from core.state import get_sku_state, mark_step_done, reset_sku
from core.workflow import STEPS, process_sku

# 页面型步骤（依赖 quoteEdit 页面，页面关闭后需要重做）
PAGE_STEPS = ["reference", "title_fill", "color", "images", "category", "skc_code", "pre_publish", "publish"]
# 文件型步骤（依赖本地文件，页面关闭不受影响）
FILE_STEPS = ["doubao_send", "title_extract"]


def reset_page_steps(sku: str):
    """重置所有页面相关步骤（保留文件型步骤）"""
    s = get_sku_state(sku)
    done = s.get("steps", {})
    for step in PAGE_STEPS:
        if done.get(step) == "done":
            from core.state import _load as _load_state, _save as _save_state
            st = _load_state()
            if sku in st.get("skus", {}) and "steps" in st["skus"][sku] and step in st["skus"][sku]["steps"]:
                del st["skus"][sku]["steps"][step]
                _save_state(st)
                print(f"  [RESET] {sku}: {step} 已清除（需从 reference 重做）")


def show_state():
    print(f"\n{'='*60}")
    for num in [41] + list(range(45, 59)):
        sku = f"DS{num:04d}"
        s = get_sku_state(sku)
        done = [st for st in STEPS if s.get("steps", {}).get(st) == "done"]
        icon = "✅" if len(done) >= 10 else "🔄" if len(done) > 0 else "⬜"
        print(f"  {icon} {sku}: {len(done)}/10 {done}")
    print()


# ===== DS0041: 重置页面步骤 =====
print("=" * 60)
print("DS0041: 页面已关，重置页面型步骤，从 reference 重新开始")
print("=" * 60)
s41 = get_sku_state("DS0041")
done41 = [st for st in STEPS if s41.get("steps", {}).get(st) == "done"]
print(f"当前: {done41}")
reset_page_steps("DS0041")

# ===== 跑剩余 SKU =====
remaining = [41] + list(range(45, 59))  # DS0041, DS0045-DS0058
print(f"\n{'='*60}")
print(f"跑 {len(remaining)} 个 SKU: {', '.join([f'DS{r:04d}' for r in remaining])}")
print(f"{'='*60}")

for idx, num in enumerate(remaining):
    sku = f"DS{num:04d}"
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir):
        print(f"[SKIP] {sku} - 目录不存在")
        continue

    s = get_sku_state(sku)
    done = [st for st in STEPS if s.get("steps", {}).get(st) == "done"]
    print(f"\n{'─'*50}")
    print(f">>> {sku} ({idx+1}/{len(remaining)}) — {len(done)}/10")
    print(f"{'─'*50}")

    try:
        ok = process_sku(sku)
        s2 = get_sku_state(sku)
        done2 = [st for st in STEPS if s2.get("steps", {}).get(st) == "done"]
        if ok and "publish" in done2:
            print(f"[OK] {sku} → 10/10 ✅ 已发布!")
        elif ok:
            print(f"[OK] {sku} → {len(done2)}/10")
        else:
            print(f"[FAIL] {sku} → {len(done2)}/10")
            # Reset page steps and retry once
            print(f"  → 重置页面步骤，重试一次...")
            reset_page_steps(sku)
            time.sleep(2)
            ok2 = process_sku(sku)
            s3 = get_sku_state(sku)
            done3 = [st for st in STEPS if s3.get("steps", {}).get(st) == "done"]
            if ok2 and "publish" in done3:
                print(f"[OK] {sku} → 10/10 ✅ (重试成功!)")
            else:
                print(f"[FAIL] {sku} → {len(done3)}/10 (重试仍失败，停止)")
                show_state()
                sys.exit(1)
    except Exception as e:
        print(f"[ERROR] {sku}: {e}")
        show_state()
        sys.exit(1)

    time.sleep(2)

show_state()
print("\n🎉 全部完成!")
