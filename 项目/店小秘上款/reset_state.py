"""重置 state：DS0081~DS0111"""
import sys, os

sys.path.insert(0, r'E:\Hermes\项目\店小秘上款')
CODEX_DIR = r'E:\Codex\script\店小秘上款2.0'
sys.path.insert(0, CODEX_DIR)
os.chdir(CODEX_DIR)

# Patch v3
import actions.browser_ops
from doubao_v3 import do_doubao_send_v3
actions.browser_ops.do_doubao_send = do_doubao_send_v3
print('v3 patched ok')

from core.state import _load as load_state, _save as save_state

skip = {'DS0080', 'DS0108', 'DS0109'}
keywords = ['正', '主图', 'model', 'front', 'tee', 'T恤']
to_run = []

for num in range(81, 112):
    sku = f'DS{num:04d}'
    if sku in skip:
        print(f'{sku} ❌ 跳过')
        continue
    d = f'D:\\Semems\\0AI\\{sku}'
    if not os.path.isdir(d):
        print(f'{sku} ❌ 目录不存在')
        continue
    has_tshirt = False
    for fname in os.listdir(d):
        if any(kw in fname for kw in keywords):
            has_tshirt = True
            break
    if not has_tshirt:
        print(f'{sku} ❌ 无T恤图')
        continue
    to_run.append(sku)
    print(f'{sku} ✅')

print(f'共 {len(to_run)} 个 SKU')

# 重建 state
state = load_state()
state['skus'] = {}
for sku in to_run:
    state['skus'][sku] = {'steps': {}, 'status': 'pending'}
save_state(state)
print('State 已重置')
