"""Lovart image upload using Playwright CDP"""
import json, time, subprocess, ctypes, sys
from ctypes import wintypes
from playwright.sync_api import sync_playwright

user32 = ctypes.windll.user32

# 1. Connect to existing Chrome via CDP
resp = subprocess.run(["curl", "-s", "http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)

p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])
context = browser.contexts[0]

page = None
for pg in context.pages:
    if 'canvas' in pg.url and 'projectId' in pg.url:
        page = pg
        break

if not page:
    print("Canvas page not found!")
    sys.exit(1)

print(f"Connected: {page.title()[:40]}")
page.set_viewport_size({"width": 2560, "height": 1400})
time.sleep(0.3)

# Click 参考图
print("1. Clicking 参考图...")
ref = page.locator("text=参考图").first
ref.click()
time.sleep(1)

# Click 从本地上传图片
print("2. Clicking 从本地上传图片...")
upload = page.locator("text=从本地上传图片")
print(f"   Visible: {upload.is_visible()}")
upload.click()
time.sleep(1.5)

# File dialog - Win API
path = r"D:\Semems\2印花\ai\1.png"
subprocess.run(['powershell', '-Command', f'Set-Clipboard -Value "{path}"'], capture_output=True, timeout=5)

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
found = [None]
def enum(hwnd, lp):
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    if '打开' in buf.value or 'Open' in buf.value:
        found[0] = hwnd
        return False
    return True

for i in range(15):
    user32.EnumWindows(WNDENUMPROC(enum), 0)
    if found[0]:
        break
    time.sleep(0.2)

print(f"3. Dialog HWND: {found[0]}")

if found[0]:
    user32.SetForegroundWindow(found[0])
    time.sleep(0.15)
    # Ctrl+V
    user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.02)
    user32.keybd_event(0x56, 0, 0, 0); time.sleep(0.02)
    user32.keybd_event(0x56, 0, 2, 0); time.sleep(0.02)
    user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.05)
    # Enter
    user32.keybd_event(0x0D, 0, 0, 0); time.sleep(0.03)
    user32.keybd_event(0x0D, 0, 2, 0)
    print("4. Path pasted!")
    time.sleep(3)
    
    # Verify
    imgs = page.locator("img").all()
    visible = [i for i in imgs if i.is_visible()]
    print(f"5. Visible images: {len(visible)}")

browser.close()
p.stop()