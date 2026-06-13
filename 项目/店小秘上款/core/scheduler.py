"""scheduler.py - 幂等调度器

每次运行只处理未完成的 SKU 和步骤。
"""
import sys, os, time
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from actions.product import scan_skus, count_skus
from core.state import get_sku_state, is_step_done, mark_step_done
from core.workflow import process_sku, STEPS
from actions.utils import setup_logger


def run_scheduler():
    """调度器主循环 - 幂等版。"""
    logger = setup_logger("scheduler")
    print("=" * 50)
    print("DS SKU 幂等调度器启动")
    print("=" * 50)

    all_skus = scan_skus()
    summary = count_skus()
    print(f"SKU 总数: {summary['total']}, 已处理: {summary['generated']}, 待处理: {summary['pending']}")
    
    # 过滤未完成的 SKU（无 title.md 或 steps 未完成）
    pending_skus = []
    for s in all_skus:
        state = get_sku_state(s["sku"])
        done_steps = [st for st in STEPS if is_step_done(s["sku"], st)]
        if len(done_steps) < len(STEPS):
            pending_skus.append(s)
    
    if not pending_skus:
        print("所有 SKU 已处理完毕")
        return
    
    print(f"待处理 SKU: {len(pending_skus)} 个")
    for s in pending_skus:
        state = get_sku_state(s["sku"])
        done = [st for st in STEPS if is_step_done(s["sku"], st)]
        todo = [st for st in STEPS if not is_step_done(s["sku"], st)]
        print(f"  {s['sku']}: {len(done)}/{len(STEPS)} 完成, 待做: {todo[0] if todo else '无'}")

    for sku_info in pending_skus:
        sku = sku_info["sku"]
        print(f"\n--- {sku} ---")
        
        try:
            success = process_sku(sku, logger)
            if success:
                print(f"[OK] {sku}")
            else:
                print(f"[FAIL] {sku}")
        except Exception as e:
            print(f"[ERROR] {sku}: {e}")
        
        time.sleep(1)

    final = count_skus()
    print(f"\n{'='*50}")
    print(f"调度器完成: {final['generated']}/{final['total']} SKU")
    print(f"{'='*50}")


def status():
    """输出当前状态。"""
    all_skus = scan_skus()
    summary = count_skus()
    print(f"SKU 总数: {summary['total']}")
    print(f"已完成: {summary['generated']}")
    print(f"待处理: {summary['pending']}")
    
    for s in all_skus:
        state = get_sku_state(s["sku"])
        done = [st for st in STEPS if is_step_done(s["sku"], st)]
        status_icon = "[OK]" if len(done) == len(STEPS) else f"[{len(done)}/{len(STEPS)}]"
        print(f"  {status_icon} {s['sku']}: title={'YES' if s['has_title'] else 'NO'}, steps={len(done)}/{len(STEPS)}")


if __name__ == "__main__":
    import sys as _sys
    if len(_sys.argv) > 1 and _sys.argv[1] == "status":
        status()
    else:
        run_scheduler()
