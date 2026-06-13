"""批量跑 DS0061 ~ DS0111"""
import sys, os, json, time, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from core.workflow import STEPS, process_sku
from core.state import _load as load_state, _save as save_state

PAGE_STEPS = ["reference", "title_fill", "color", "images", "category", "skc_code", "pre_publish", "publish"]
STATE_FILE = os.path.join(os.path.dirname(__file__), "assets", "state.json")

def close_quote_edit():
    """关闭所有 quoteEdit 页面"""
    try:
        resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
        pages = json.loads(resp.read())
        for p in pages:
            if "quoteEdit" in p.get("url", ""):
                pid = p["id"]
                req = urllib.request.Request(f"http://127.0.0.1:9222/json/close/{pid}", method="PUT")
                urllib.request.urlopen(req)
                print(f"  [CLOSE] quoteEdit closed")
    except Exception as e:
        print(f"  [WARN] close quoteEdit failed: {e}")

def ensure_state(sku):
    """确保 SKU 在 state 中有空记录"""
    with open(STATE_FILE, encoding="utf-8") as f:
        data = json.load(f)
    if sku not in data.get("skus", {}):
        data.setdefault("skus", {})[sku] = {"steps": {}, "status": "pending", "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

def check_sku_dir(sku):
    return os.path.isdir(f"D:\\Semems\\0AI\\{sku}")

# 要跑的 SKU
start, end = 61, 111
total = end - start + 1
success, failed = 0, 0

print(f"{'='*50}")
print(f"批量：DS0061 ~ DS{end:04d}（共 {total} 个）")
print(f"{'='*50}")

for num in range(start, end + 1):
    sku = f"DS{num:04d}"
    
    if not check_sku_dir(sku):
        print(f"\n[SKIP] {sku} - 目录不存在")
        continue
    
    # 清理旧编辑页
    close_quote_edit()
    
    # 确保状态
    ensure_state(sku)
    
    print(f"\n{'─'*50}")
    print(f">>> [{num-start+1}/{total}] {sku}")
    
    try:
        ok = process_sku(sku)
        if ok:
            print(f"[OK] {sku} ✅")
            success += 1
        else:
            print(f"[FAIL] {sku} ❌")
            failed += 1
            print("遇到问题，停止批量！")
            break
    except Exception as e:
        print(f"[ERROR] {sku}: {e}")
        failed += 1
        print("遇到异常，停止批量！")
        break
    
    time.sleep(1)

print(f"\n{'='*50}")
print(f"批量完成：成功 {success}，失败 {failed}")
print(f"{'='*50}")
