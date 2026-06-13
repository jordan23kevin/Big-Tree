
import json
path = "E:/Codex/script/店小秘上款2.0/assets/state.json"
with open(path, 'r', encoding='utf-8') as f:
    data = json.load(f)

for sku in ["DS0050", "DS0051", "DS0052"]:
    if sku not in data['skus']:
        print(f"{sku}: not found")
        continue
    info = data['skus'][sku]
    steps = info['steps']
    done = list(steps.keys())
    print(f"{sku} completed steps: {done}")
    print(f"Number of done steps: {len(done)}/10")
