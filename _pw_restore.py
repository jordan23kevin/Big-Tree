"""Restore right panel and configure model"""
import json, time, subprocess
from playwright.sync_api import sync_playwright

resp = subprocess.run(["curl","-s","http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)

p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])
page = browser.contexts[0].pages[0]
page.set_viewport_size({"width": 2560, "height": 1400})
time.sleep(0.3)

# Try clicking 对话 to toggle panel back
print("1. Clicking 对话 to restore panel...")
dlg = page.locator("button").filter(has_text="对话")
if dlg.is_visible():
    dlg.click()
    time.sleep(2)

# Check if panel is back
right = page.locator('[class*="right-panel"]').first
print(f"Right panel visible: {right.is_visible()}")

ta = page.locator("textarea[placeholder*='今天']")
print(f"Textarea: {'visible' if ta.is_visible() else 'hidden'}")

# Now configure model
print("\n2. Clicking settings...")
settings = page.locator("button").filter(has_text="中 · 1:1")
settings.first.click(timeout=5000)
time.sleep(1.5)

# Find on-screen GPT Image 2
print("3. Finding GPT Image 2 (y>500)...")
all_gpt = page.locator("text=GPT Image 2")
found = False
for i in range(all_gpt.count()):
    el = all_gpt.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        if bb and bb['y'] > 500 and bb['y'] < 1400:
            print(f"   at ({bb['x']:.0f}, {bb['y']:.0f})")
            el.click()
            time.sleep(1)
            found = True
            break
if not found:
    print("   NOT FOUND on screen")

# 低
print("4. Finding 低 (y>500)...")
all_low = page.locator("text=低")
for i in range(all_low.count()):
    el = all_low.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        if bb and bb['y'] > 500 and bb['y'] < 1400:
            print(f"   at ({bb['x']:.0f}, {bb['y']:.0f})")
            el.click()
            time.sleep(0.5)
            break

# auto
print("5. Finding auto (y>500)...")
all_auto = page.locator("text=auto")
for i in range(all_auto.count()):
    el = all_auto.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        if bb and bb['y'] > 500 and bb['y'] < 1400:
            print(f"   at ({bb['x']:.0f}, {bb['y']:.0f})")
            el.click()
            time.sleep(0.5)
            break

# 1 img
print("6. Finding 1 img (y>500)...")
all_one = page.locator("text=1 img")
for i in range(all_one.count()):
    el = all_one.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        if bb and bb['y'] > 500 and bb['y'] < 1400:
            print(f"   at ({bb['x']:.0f}, {bb['y']:.0f})")
            el.click()
            time.sleep(0.5)
            break

# Close panel - click the empty area of the right panel itself, not the canvas
print("7. Closing panel (click empty area)...")
if right.is_visible():
    right.click(position={"x": 50, "y": 600})
    time.sleep(1)

# Verify
print("8. Verify:")
btns = page.locator("button").all()
for b in btns:
    t = b.text_content()
    if t and ('低' in t or 'GPT' in t or '中' in t or 'img' in t or (t.strip().isdigit())):
        print(f"   '{t.strip()}'")

browser.close()
p.stop()