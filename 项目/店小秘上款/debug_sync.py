
import traceback
from core.workflow import process_sku

try:
    print("Starting DS0050 with full debug...")
    result = process_sku('DS0050')
    print(f"\nDone, result: {result}")
except Exception as e:
    print("\n=== EXCEPTION OCCURRED ===")
    traceback.print_exc()
