"""
最后一次续跑：DS0047, DS0049-DS0058
对部分完成的先 reset 页面步骤，每个 SKU 最多重试2次
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))

from core.state import get_sku_state
from core.workflow import STEPS, process_sku

PAGE_STEPS = ["reference", "title_fill", "color", "images", "category", "skc_code", "pre_publish", "publish"]


def reset_page_steps(sku: str):
    """重置页面步骤（保留 doubao_send / title_extract 文件型步骤）"""
    from core.state import _load as _load_state, _save as _save_state
    st = _load_state()
    if sku not in st.get("skus", {}):
        return
    changed = False
    for step in PAGE_STEPS:
        if step in st["skus"][sku].get("steps", {}):
            del st["skus"][sku]["steps"][step]
            changed = True
    if changed:
        _save_state(st)
        print(f"  [RESET] {sku}: 页面步骤已清除")


def show_done():
    for num in [47, 49, 50] + list(range(51, 59)):
        sku = f"DS{num:04d}"
        s = get_sku_state(sku)
        done = [st for st in STEPS if s.get("steps", {}).get(st) == "done"]
        icon = "✅" if len(done) >= 10 else "🔄" if len(done) > 0 else "⬜"
        print(f"  {icon} {sku}: {len(done)}/10")


# 要跑的 SKU（先重置页面步骤）
remaining = [47, 49, 50] + list(range(51, 59))
for num in remaining:
    sku = f"DS{num:04d}"
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir):
        print(f"[SKIP] {sku} - 目录不存在")
        continue

    # 重置页面步骤
    reset_page_steps(sku)

    s = get_sku_state(sku)
    done = [st for st in STEPS if s.get("steps", {}).get(st) == "done"]
    print(f"\n{'─'*50}")
    print(f">>> {sku} ({remaining.index(num)+1}/{len(remaining)}) — 重置后 {len(done)}/10")

    for attempt in range(3):
        try:
            ok = process_sku(sku)
            s2 = get_sku_state(sku)
            done2 = [st for st in STEPS if s2.get("steps", {}).get(st) == "done"]
            if ok and "publish" in done2:
                print(f"[OK] {sku} → 10/10 ✅ 已发布!")
                break
            elif ok:
                print(f"[OK] {sku} → {len(done2)}/10（但未发布）")
                break
            else:
                print(f"[FAIL] {sku} → {len(done2)}/10 (尝试 {attempt+1})")
                if attempt < 2:
                    reset_page_steps(sku)
                    time.sleep(2)
        except Exception as e:
            print(f"[ERROR] {sku}: {e} (尝试 {attempt+1})")
            if attempt < 2:
                reset_page_steps(sku)
                time.sleep(2)

    time.sleep(2)

print(f"\n{'='*50}")
print("全部完成！最终状态：")
show_done()
