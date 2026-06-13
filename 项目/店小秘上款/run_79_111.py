"""从 DS0079 继续，失败则自动跳过继续"""
import sys, os, time, urllib.request, json

sys.path.insert(0, os.path.dirname(__file__))
from core.workflow import process_sku

STATE_FILE = os.path.join(os.path.dirname(__file__), "assets", "state.json")

def close_quote_edit():
    try:
        resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
        for p in json.loads(resp.read()):
            if "quoteEdit" in p.get("url", ""):
                req = urllib.request.Request(f"http://127.0.0.1:9222/json/close/{p['id']}", method="PUT")
                urllib.request.urlopen(req)
    except: pass

def has_tshirt_images(sku):
    sku_dir = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(sku_dir): return False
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

skus = [f"DS{num:04d}" for num in range(79, 112)]
valid = [s for s in skus if has_tshirt_images(s)]
skipped = [s for s in skus if not has_tshirt_images(s)]
if skipped:
    print(f"跳过（无图）: {', '.join(skipped)}")

print(f"{'='*50}")
print(f"继续：DS0079 ~ DS0111（有效 {len(valid)} 个）")
print(f"{'='*50}")

ok_count, fail_count = 0, 0
for idx, sku in enumerate(valid, 1):
    close_quote_edit()
    ensure_state(sku)
    print(f"\n>>> [{idx}/{len(valid)}] {sku}")
    try:
        r = process_sku(sku)
        if r:
            print(f"[OK] {sku} ✅")
            ok_count += 1
        else:
            print(f"[SKIP] {sku} ❌ 跳过继续")
            fail_count += 1
    except Exception as e:
        print(f"[SKIP] {sku} 异常: {e} 跳过继续")
        fail_count += 1
    time.sleep(1)

print(f"\n{'='*50}")
print(f"完成：成功 {ok_count}，跳过 {fail_count}")
print(f"{'='*50}")
