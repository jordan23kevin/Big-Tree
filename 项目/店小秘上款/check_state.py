
import json
path = "E:/Codex/script/店小秘上款2.0/assets/state.json"
with open(path, 'r', encoding='utf-8') as f:
    data = json.load(f)

sku = "DS0050"
info = data['skus'][sku]
steps = info['steps']
done = list(steps.keys())
print(f"DS0050 completed steps: {done}")
print(f"Number of done steps: {len(done)}/10")
