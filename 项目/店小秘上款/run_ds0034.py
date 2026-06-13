"""只跑 DS0034，从零开始"""
import sys, os, asyncio
sys.path.insert(0, os.path.dirname(__file__))

from core.workflow import process_sku

sku = "DS0034"
print(f"=== 处理 {sku} ===")
success = process_sku(sku)
if success:
    print(f"[OK] {sku} 完成（跑到发布前停止）")
else:
    print(f"[FAIL] {sku}")
