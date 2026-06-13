
import sys
sys.path.insert(0, 'E:/Codex/script/店小秘上款2.0')
from actions.product import get_color_images

result = get_color_images('D:/Semems/0AI/DS0050')
print(f"Result: {result}")
print(f"Is empty: {result == {}}")
