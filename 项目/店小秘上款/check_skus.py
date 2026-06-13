"""检查哪些 DS SKU 有 T恤图可以上款"""
import os

keywords = ['正', '主图', 'model', 'front', 'tee', 'T恤']
skus = [f'DS{num:04d}' for num in range(79, 112)]
skip_skus = ['DS0080']  # 用户指定跳过

for sku in skus:
    if sku in skip_skus:
        print(f'{sku} ❌ 用户指定跳过')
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
        print(f'{sku} ❌ 无T恤图（跳过）')
        continue
    print(f'{sku} ✅ 有T恤图（运行）')
