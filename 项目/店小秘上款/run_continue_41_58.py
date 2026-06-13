"""
续跑 DS0041-DS0058（DS0041 已有前5步，从 images 续跑）
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))

from core.state import get_sku_state
from core.workflow import STEPS, process_sku


def show_state():
    print(f"\n{'='*60}")
    for num in range(41, 59):
        sku = f"DS{num:04d}"
        s = get_sku_state(sku)
        done = [st for st in STEPS if s.get("steps", {}).get(st) == "done"]
        icon = "✅" if len(done) >= 10 else "🔄" if len(done) > 0 else "⬜"
        print(f"  {icon} {sku}: {len(done)}/10")
    print()


total = 59
for num in range(41, total):
    sku = f"DS{num:04d}"
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir):
        print(f"[SKIP] {sku} - 目录不存在")
        continue

    s = get_sku_state(sku)
    done = [st for st in STEPS if s.get("steps", {}).get(st) == "done"]
    print(f"\n{'─'*50}")
    print(f">>> {sku} ({num-40}/{(total-41)}) — {len(done)}/10 steps done")
    print(f"{'─'*50}")

    try:
        ok = process_sku(sku)
        s2 = get_sku_state(sku)
        done2 = [st for st in STEPS if s2.get("steps", {}).get(st) == "done"]
        if ok:
            print(f"[OK] {sku} → {len(done2)}/10 ✅ {'已发布!' if 'publish' in done2 else ''}")
        else:
            print(f"[FAIL] {sku} → {len(done2)}/10")
    except Exception as e:
        print(f"[ERROR] {sku}: {e}")

    time.sleep(2)

show_state()
print("\n完成!")
