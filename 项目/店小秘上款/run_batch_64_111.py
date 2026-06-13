"""批量跑有 T恤图的 SKU - DS0064 ~ DS0111，跳过无图的"""
import sys, os, json, time, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from core.workflow import process_sku

STATE_FILE = os.path.join(os.path.dirname(__file__), "assets", "state.json")

def close_quote_edit():
    try:
        resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
        pages = json.loads(resp.read())
        for p in pages:
            if "quoteEdit" in p.get("url", ""):
                pid = p["id"]
                req = urllib.request.Request(f"http://127.0.0.1:9222/json/close/{pid}", method="PUT")
                urllib.request.urlopen(req)
    except: pass

def has_tshirt_images(sku):
    """检查是否有 T恤图"""
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir):
        return False
    for f in os.listdir(sku_dir):
        if any(k in f for k in ["正", "主图", "model", "front", "tee", "T恤"]):
            return True
    return False

def ensure_state(sku):
    with open(STATE_FILE, encoding="utf-8") as f:
        data = json.load(f)
    if sku not in data.get("skus", {}):
        data.setdefault("skus", {})[sku] = {"steps": {}, "status": "pending", "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

# 要跑的 SKU 列表
all_skus = [f"DS{num:04d}" for num in range(64, 112)]
valid_skus = [s for s in all_skus if has_tshirt_images(s)]
skipped = [s for s in all_skus if not has_tshirt_images(s)]

if skipped:
    print(f"跳过（无T恤图）: {', '.join(skipped)}")

print(f"{'='*50}")
print(f"批量上款：DS0064 ~ DS0111（有效 {len(valid_skus)} 个）")
print(f"{'='*50}")

success, failed = 0, 0
for idx, sku in enumerate(valid_skus, 1):
    close_quote_edit()
    ensure_state(sku)
    
    print(f"\n{'─'*50}")
    print(f">>> [{idx}/{len(valid_skus)}] {sku}")
    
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
