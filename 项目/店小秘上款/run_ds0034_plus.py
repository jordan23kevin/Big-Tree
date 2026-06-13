"""从 DS0034 开始逐个处理到 DS0058"""
import sys, os, time
sys.path.insert(0, os.path.dirname(__file__))

from core.workflow import process_sku
from core.state import get_sku_state, is_step_done
from core.workflow import STEPS

start = 34
end = 58

print("=" * 50)
print(f"处理 DS{start:04d} ~ DS{end:04d}")
print("=" * 50)

for num in range(start, end + 1):
    sku = f"DS{num:04d}"

    # 检查目录是否存在
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir):
        print(f"[SKIP] {sku} - 目录不存在")
        continue

    # 检查当前步骤状态
    done = [st for st in STEPS if is_step_done(sku, st)]
    if len(done) == len(STEPS):
        print(f"[SKIP] {sku} - 已完成 10/10 步")
        continue

    print(f"\n--- {sku} ({len(done)}/{len(STEPS)} steps done) ---")
    try:
        success = process_sku(sku)
        if success:
            print(f"[OK] {sku}")
        else:
            print(f"[FAIL] {sku}")
    except Exception as e:
        print(f"[ERROR] {sku}: {e}")

    time.sleep(1)

print(f"\n{'='*50}")
print("完成")
