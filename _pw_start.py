"""Restart Lovart workflow: maximize Chrome, navigate, switch to image mode + GPT Image 2"""
import json, time, subprocess, ctypes
from ctypes import wintypes
from playwright.sync_api import sync_playwright

user32 = ctypes.windll.user32

# ---- Close restore dialogs ----
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
def close_restore():
    closed = []
    def enum(hwnd, lp):
        if not user32.IsWindowVisible(hwnd): return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        t = buf.value
        if t and '恢复' in t:
            rect = wintypes.RECT()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if rect.right - rect.left < 800:
                user32.PostMessageW(hwnd, 0x0010, 0, 0)
                closed.append(t)
        return True
    user32.EnumWindows(WNDENUMPROC(enum), 0)
    return closed
closed = close_restore()
if closed:
    print(f"Closed restore dialogs: {closed}")

# ---- Connect Playwright to Chrome ----
resp = subprocess.run(["curl","-s","http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)
p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])
context = browser.contexts[0]

# ---- Navigate to Lovart projects ----
page = context.new_page()
print("Navigating to Lovart projects...")
page.goto("https://www.lovart.ai/zh/projects", wait_until="domcontentloaded")
time.sleep(3)

# ---- Maximize Chrome window ----
# Find Chrome window
chrome_hwnd = None
def find_chrome(hwnd, lp):
    global chrome_hwnd
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    if 'Lovart' in buf.value:
        chrome_hwnd = hwnd
        return False
    return True
user32.EnumWindows(WNDENUMPROC(find_chrome), 0)

if chrome_hwnd:
    user32.ShowWindow(chrome_hwnd, 9)  # SW_RESTORE
    time.sleep(0.3)
    user32.ShowWindow(chrome_hwnd, 3)  # SW_MAXIMIZE
    time.sleep(0.5)
    rect = wintypes.RECT()
    user32.GetWindowRect(chrome_hwnd, ctypes.byref(rect))
    print(f"Chrome maximized: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")
    user32.SetForegroundWindow(chrome_hwnd)
    time.sleep(0.3)

# ---- Wait for user to confirm login ----
# Already logged in from previous session

# ---- Find existing project (updated today = May 31) ----
print("Looking for recent project...")
time.sleep(2)
projects = page.locator("text=更新于 May 31")
count = projects.count()
print(f"Projects updated today: {count}")

# Click the first one from today
if count > 0:
    projects.first.click()
    print("Clicked project...")
else:
    # Click most recent project card
    cards = page.locator('[class*="grid"] [class*="clickable"], [class*="project"]')
    cards.first.click()
    print("Clicked first project...")

time.sleep(5)

# ---- Now in canvas ----
print(f"Canvas URL: {page.url[:80]}")

# ---- Switch to Image mode if needed ----
# Check current mode
btn_texts = page.locator("button").all_text_contents()
mode_text = " | ".join([t.strip() for t in btn_texts if t.strip()])
print(f"Buttons: {mode_text[:200]}")

# If in Agent mode, switch to 图像
agent_btn = page.locator("button:has-text('Agent')")
if agent_btn.is_visible():
    print("Switching to image mode...")
    agent_btn.click()
    time.sleep(1)
    img_option = page.locator("text=图像")
    if img_option.is_visible():
        img_option.click()
        time.sleep(1)

# ---- Check/switch model settings ----
# Looking for the settings button
settings_btn = page.locator("button:has-text('· 1:1 ·')")
if settings_btn.is_visible():
    print("Opening model settings...")
    settings_btn.click()
    time.sleep(1.5)
    
    # Click GPT Image 2
    gpt = page.locator("text=GPT Image 2").last
    if gpt.is_visible():
        gpt.click()
        print("Selected GPT Image 2")
        time.sleep(0.8)
    
    # Click 低
    low = page.locator("text=低").last
    if low.is_visible():
        low.click()
        time.sleep(0.5)
    
    # Click auto
    auto = page.locator("text=auto").last
    if auto.is_visible():
        auto.click()
        time.sleep(0.5)
    
    # Click 1 img
    one = page.locator("text=1 img").last
    if one.is_visible():
        one.click()
        time.sleep(0.5)
    
    # Close panel by clicking canvas
    canvas = page.locator("canvas").first
    canvas.click(position={"x": 100, "y": 100})
    time.sleep(1)
    
    # Verify
    after = page.locator("button").all_text_contents()
    print(f"After config: {' | '.join([t.strip() for t in after if t.strip()])[:200]}")

print("\nReady for next step. Please let me know to continue.")

browser.close()
p.stop()