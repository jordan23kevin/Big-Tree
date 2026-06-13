
import traceback
from core.workflow import process_sku
try:
    process_sku('DS0050')
except Exception as e:
    traceback.print_exc()
