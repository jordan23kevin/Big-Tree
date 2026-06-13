
import asyncio
import traceback
from core.workflow import process_sku

async def run():
    try:
        await process_sku('DS0050')
    except Exception as e:
        print("\n=== EXCEPTION OCCURRED ===")
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(run())
