"""Configure model - with proper on-screen element filtering"""
import json, time, subprocess
from playwright.sync_api import sync_playwright

resp = subprocess.run(["curl","-s","http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)

p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])
page = browser.contexts[0].pages[0]
page.set_viewport_size({"width": 2560, "height": 1400})
time.sleep(0.3)

def find_visible_text(text, min_y=0):
    """Find the first on-screen text element with given text"""
    els = page.locator(f"text={text}")
    count = els.count()
    for i in range(count):
        el = els.nth(i)
        if el.is_visible():
            bb = el.bounding_box()
            if bb and bb['y'] >= min_y and bb['y'] < 1400 and bb['x'] > 0:
                return el, bb
    return None, None

# Step 1: Click settings
print("1. Clicking settings...")
settings = page.locator("button").filter(has_text="中 · 1:1")
settings.first.click(timeout=5000)
time.sleep(1.5)

# Step 2: Find on-screen GPT Image 2
print("2. Finding on-screen GPT Image 2...")
el, bb = find_visible_text("GPT Image 2", min_y=500)
if el:
    print(f"   Found at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
    el.click()
    time.sleep(1)
else:
    print("   NOT FOUND on screen!")

# Step 3: 低
print("3. Finding 低...")
el, bb = find_visible_text("低", min_y=500)
if el:
    print(f"   Found at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
    el.click()
    time.sleep(0.5)

# Step 4: auto
print("4. Finding auto...")
el, bb = find_visible_text("auto", min_y=500)
if el:
    print(f"   Found at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
    el.click()
    time.sleep(0.5)

# Step 5: 1 img
print("5. Finding 1 img...")
el, bb = find_visible_text("1 img", min_y=500)
if el:
    print(f"   Found at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
    el.click()
    time.sleep(0.5)

# Step 6: Close panel - press Escape
print("6. Closing panel (Escape)...")
page.keyboard.press("Escape")
time.sleep(1)

# Step 7: Verify
print("7. Verify settings:")
btns = page.locator("button").all()
for b in btns:
    t = b.text_content()
    if t and ('低' in t or 'GPT' in t or '中' in t or 'img' in t or (t.strip().isdigit() and b.bounding_box() and b.bounding_box()['y'] > 1300)):
        print(f"   '{t.strip()}'")

browser.close()
p.stop()