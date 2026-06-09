"""Configure GPT Image 2 with visible element checks"""
import json, time, subprocess
from playwright.sync_api import sync_playwright

resp = subprocess.run(["curl","-s","http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)

p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])
page = browser.contexts[0].pages[0]
page.set_viewport_size({"width": 2560, "height": 1400})
time.sleep(0.3)

# Step 1: Click settings button
print("1. Clicking settings '中 · 1:1 · 1 img'...")
settings = page.locator("button").filter(has_text="中 · 1:1")
settings.first.click(timeout=5000)
time.sleep(1.5)

# Step 2: Find visible GPT Image 2 in the panel (not in chat messages)
print("2. Looking for GPT Image 2...")
all_gpt = page.locator("text=GPT Image 2")
count = all_gpt.count()
print(f"   Found {count} 'GPT Image 2' elements")

# Try visible ones
for i in range(count):
    el = all_gpt.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        print(f"   Visible at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
        el.click()
        time.sleep(1)
        break

# Step 3: Find visible 低
print("3. Looking for 低...")
all_low = page.locator("text=低")
count_low = all_low.count()
print(f"   Found {count_low} '低' elements")
for i in range(count_low):
    el = all_low.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        if bb and bb['y'] > 500:  # not the top-nav one
            print(f"   Visible at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
            el.click()
            time.sleep(0.5)
            break

# Step 4: Find visible auto
print("4. Looking for auto...")
all_auto = page.locator("text=auto")
for i in range(all_auto.count()):
    el = all_auto.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        if bb and bb['y'] > 500:
            print(f"   Visible at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
            el.click()
            time.sleep(0.5)
            break

# Step 5: Find visible 1 img
print("5. Looking for 1 img...")
all_one = page.locator("text=1 img")
for i in range(all_one.count()):
    el = all_one.nth(i)
    if el.is_visible():
        bb = el.bounding_box()
        if bb and bb['y'] > 500:
            print(f"   Visible at ({bb['x']:.0f}, {bb['y']:.0f}) - clicking")
            el.click()
            time.sleep(0.5)
            break

# Step 6: Close panel
print("6. Closing panel...")
page.locator("canvas").first.click(position={"x": 200, "y": 300}, timeout=3000)
time.sleep(1)

# Step 7: Verify
print("7. Verification:")
bottom = page.locator("button").filter(has_not_text="")
for b in page.locator("button").all():
    t = b.text_content()
    if t and (t.strip().isdigit() or '低' in t or 'img' in t):
        print(f"   '{t.strip()}'")

browser.close()
p.stop()