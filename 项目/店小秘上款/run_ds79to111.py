"""DS0079~DS0111 批量上款，跳过无T恤图的"""
import sys, os, time, urllib.request, json
sys.path.insert(0, os.path.dirname(__file__))
from core.workflow import process_sku

STATE_FILE = os.path.join(os.path.dirname(__file__), "assets", "state.json")

def close_quote():
    try:
        for p in json.loads(urllib.request.urlopen("http://127.0.0.1:9222/json").read()):
            if "quoteEdit" in p.get("url", ""):
                urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:9222/json/close/{p['id']}", method="PUT"))
    except:
        pass

def has_img(sku):
    d = f"D:\\Semems\\0AI\\{sku}"
    if not os.path.isdir(d):
        return False
    keywords = ["正", "主图", "model", "front", "tee", "T恤"]
    for fname in os.listdir(d):
        for kw in keywords:
            if kw in fname:
                return True
    return False

def ensure_state(sku):
    with open(STATE_FILE) as f:
        data = json.load(f)
    if sku not in data.get("skus", {}):
        data.setdefault("skus", {})[sku] = {"steps": {}, "status": "pending", "updated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with open(STATE_FILE, "w") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

# 从 DS0079 到 DS0111
all_skus = [f"DS{num:04d}" for num in range(79, 112)]
valid = [s for s in all_skus if has_img(s)]
skipped = [s for s in all_skus if not has_img(s)]

if skipped:
    print(f"跳过无图: {', '.join(skipped)}")

print(f"\nDS0079~DS0111 有效 {len(valid)} 个")
print("=" * 40)

ok, fail = 0, 0
for i, sku in enumerate(valid, 1):
    close_quote()
    ensure_state(sku)
    print(f"\n>>> [{i}/{len(valid)}] {sku}")
    sys.stdout.flush()
    try:
        r = process_sku(sku)
        if r:
            print(f"[OK] {sku} ✅")
            ok += 1
        else:
            print(f"[SKIP] {sku} ❌")
            fail += 1
    except Exception as e:
        print(f"[SKIP] {sku}: {e}")
        fail += 1
    time.sleep(1)

print(f"\n{'=' * 40}")
print(f"完成: 成功 {ok}，跳过 {fail}")
