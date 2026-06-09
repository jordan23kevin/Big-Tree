"""Configure GPT Image 2 · 低 · auto · 1 img via Playwright"""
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
print("1. Clicking settings button '中 · 1:1 · 1 img'...")
settings = page.locator("button:has-text('中 · 1:1 · 1 img')")
settings.click()
time.sleep(1.5)

# Step 2: Click GPT Image 2
print("2. Selecting GPT Image 2...")
gpt = page.locator("text=GPT Image 2").last
if gpt.is_visible():
    gpt.click()
    print("   clicked GPT Image 2")
    time.sleep(1)

# Step 3: Click 低
print("3. Selecting 低...")
low = page.locator("text=低").last
if low.is_visible():
    low.click()
    print("   clicked 低")
    time.sleep(0.5)

# Step 4: Click auto
print("4. Selecting auto...")
auto = page.locator("text=auto").last
if auto.is_visible():
    auto.click()
    print("   clicked auto")
    time.sleep(0.5)

# Step 5: Click 1 img
print("5. Selecting 1 img...")
one = page.locator("text=1 img").last
if one.is_visible():
    one.click()
    print("   clicked 1 img")
    time.sleep(0.5)

# Step 6: Close panel by clicking canvas
print("6. Closing panel...")
canvas = page.locator("canvas").first
canvas.click(position={"x": 200, "y": 300})
time.sleep(1)

# Step 7: Verify
btns = page.locator("button").all()
print("7. After config:")
for b in btns:
    t = b.text_content()
    if t and ('低' in t or 'GPT' in t or '中' in t or 'img' in t or t.strip().isdigit()):
        print(f"   '{t.strip()}'")

browser.close()
p.stop()