import sys
sys.path.insert(0, "E:\\Codex\\script\\店小秘上款2.0")
from core.state import reset_sku, mark_step_done
from core.workflow import process_sku
reset_sku("DS0010")
mark_step_done("DS0010", "publish")
success = process_sku("DS0010")
print(f"\nResult: {success}")
