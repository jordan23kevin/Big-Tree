"""美图坐标记录器 - 监听鼠标左键点击,记录屏幕+窗口相对坐标"""
import ctypes, time, json, sys
from ctypes import wintypes

user32 = ctypes.windll.user32
clicks = []

def find_meitu():
    found = [None]
    def enum_proc(hwnd, lparam):
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        t = buf.value
        if t and ("美圖" in t or "美图" in t):
            found[0] = hwnd
            return False
        return True
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows(WNDENUMPROC(enum_proc), 0)
    return found[0]

def get_rect(hwnd):
    rect = wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect

print("=" * 50)
print("美图坐标记录器 - 去操作美图吧")
print("操作完回来按 Ctrl+C 停止")
print("=" * 50)

last_state = 0
last_t = 0
n = 0

try:
    while True:
        s = user32.GetAsyncKeyState(0x01) & 0x8000
        now = time.time()
        if s and not last_state and (now - last_t) > 0.4:
            pt = wintypes.POINT()
            user32.GetCursorPos(ctypes.byref(pt))
            hwnd = find_meitu()
            info = {"abs_x": pt.x, "abs_y": pt.y}
            if hwnd:
                r = get_rect(hwnd)
                info["rel_x"] = pt.x - r.left
                info["rel_y"] = pt.y - r.top
                info["win_x"] = r.left
                info["win_y"] = r.top
                info["win_w"] = r.right - r.left
                info["win_h"] = r.bottom - r.top
                print(f"  [{n+1}] rel=({info['rel_x']},{info['rel_y']})  abs=({pt.x},{pt.y})  win={info['win_w']}x{info['win_h']}")
            else:
                print(f"  [{n+1}] abs=({pt.x},{pt.y})  rel=(无美图窗口)")
            clicks.append(info)
            n += 1
            last_t = now
        last_state = s
        time.sleep(0.05)
except KeyboardInterrupt:
    pass

print(f"\n共 {n} 次点击\n")
print("相对坐标汇总:")
for i, c in enumerate(clicks, 1):
    rx = c.get("rel_x", "?")
    ry = c.get("rel_y", "?")
    print(f"  点击{i}: rel=({rx}, {ry})")

out = r"C:\Users\Administrator\Documents\Temu全自动工程\meitu_clicks.json"
clean = [{k: v for k, v in c.items() if isinstance(v, int)} for c in clicks]
with open(out, "w", encoding="utf-8") as f:
    json.dump(clean, f, ensure_ascii=False, indent=2)
print(f"\n已保存到 {out}")

