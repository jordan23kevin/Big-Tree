import ctypes, time
from ctypes import wintypes

user32 = ctypes.windll.user32

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
chrome = [None]
def find(hwnd, lp):
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    t = buf.value
    if 'Lovart' in t:
        chrome[0] = hwnd
        return False
    return True

user32.EnumWindows(WNDENUMPROC(find), 0)

if chrome[0]:
    # F11 to exit fullscreen
    user32.SetForegroundWindow(chrome[0])
    time.sleep(0.3)
    user32.keybd_event(0x7A, 0, 0, 0)
    time.sleep(0.05)
    user32.keybd_event(0x7A, 0, 2, 0)
    time.sleep(0.5)
    # Then maximize
    user32.ShowWindow(chrome[0], 3)  # SW_MAXIMIZE
    time.sleep(0.5)
    rect = wintypes.RECT()
    user32.GetWindowRect(chrome[0], ctypes.byref(rect))
    print(f"Chrome: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")
else:
    print("Chrome not found")