import ctypes, time
from ctypes import wintypes

user32 = ctypes.windll.user32
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

# List all visible windows with their titles and rects
windows = []
def enum_all(hwnd, lparam):
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    t = buf.value
    if t and len(t) > 2:
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        w, h = rect.right - rect.left, rect.bottom - rect.top
        windows.append((t, hwnd, rect.left, rect.top, rect.right, rect.bottom, w, h))
    return True

user32.EnumWindows(WNDENUMPROC(enum_all), 0)

# Find Chrome (lovart) and terminal
chrome_hwnd = None
term_hwnd = None
for title, hwnd, l, t, r, b, w, h in windows:
    print(f"  {hwnd}: '{title[:40]}' ({l},{t})-({r},{b}) {w}x{h}")
    if 'lovart' in title.lower() and 'dev' not in title.lower():
        chrome_hwnd = hwnd
    elif ('Lovart' in title and 'dev' not in title.lower()):
        chrome_hwnd = hwnd
    elif 'chrome' in title.lower() and len(title) > 3 and 'devtools' not in title.lower() and 'developer' not in title.lower():
        if chrome_hwnd is None:
            chrome_hwnd = hwnd  # fallback

# For terminal, look for MINGW/bash/hermes
for title, hwnd, l, t, r, b, w, h in windows:
    if ('MINGW' in title or 'bash' in title.lower() or 'hermes' in title.lower()) and w > 300:
        term_hwnd = hwnd

print(f"\nChrome: {chrome_hwnd}, Terminal: {term_hwnd}")

screen_w = user32.GetSystemMetrics(0)
screen_h = user32.GetSystemMetrics(1)
print(f"Screen: {screen_w}x{screen_h}")

if chrome_hwnd:
    # First maximize chrome to fullscreen to ensure proper state
    user32.ShowWindow(chrome_hwnd, 1)  # SW_SHOWNORMAL
    time.sleep(0.3)
    user32.SetForegroundWindow(chrome_hwnd)
    time.sleep(0.3)
    # Win+Right to snap right
    user32.keybd_event(0x5B, 0, 0, 0); time.sleep(0.05)
    user32.keybd_event(0x27, 0, 0, 0); time.sleep(0.05)
    user32.keybd_event(0x27, 0, 2, 0); time.sleep(0.05)
    user32.keybd_event(0x5B, 0, 2, 0); time.sleep(0.8)
    
    rect = wintypes.RECT()
    user32.GetWindowRect(chrome_hwnd, ctypes.byref(rect))
    print(f"Chrome after Right: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")

if term_hwnd:
    user32.SetForegroundWindow(term_hwnd)
    time.sleep(0.3)
    user32.keybd_event(0x5B, 0, 0, 0); time.sleep(0.05)
    user32.keybd_event(0x25, 0, 0, 0); time.sleep(0.05)
    user32.keybd_event(0x25, 0, 2, 0); time.sleep(0.05)
    user32.keybd_event(0x5B, 0, 2, 0); time.sleep(0.8)
    
    rect = wintypes.RECT()
    user32.GetWindowRect(term_hwnd, ctypes.byref(rect))
    print(f"Terminal after Left: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")

# Set Chrome focus back
if chrome_hwnd:
    user32.SetForegroundWindow(chrome_hwnd)
    time.sleep(0.3)