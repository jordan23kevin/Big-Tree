"""Check canvas state and configure model"""
import json, time, subprocess
from playwright.sync_api import sync_playwright

resp = subprocess.run(["curl","-s","http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)

p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])
page = browser.contexts[0].pages[0]

print(f"URL: {page.url[:80]}")
page.set_viewport_size({"width": 2560, "height": 1400})
time.sleep(0.5)

# Check all visible buttons
btns = page.locator("button").all()
btn_info = []
for b in btns:
    t = b.text_content()
    if t and t.strip():
        btn_info.append(t.strip())
print(f"Buttons: {' | '.join(btn_info[:20])}")

# Check credits (top of page)
credits = page.locator("span.text-xs").all()
for c in credits:
    if c.is_visible():
        print(f"Credit element: '{c.text_content()}' at y≈{c.bounding_box()['y']:.0f}")

# Check if in image mode and model is set
settings = page.locator("button:has-text('GPT'), button:has-text('低'), button:has-text('中')")
for s in settings.all():
    if s.is_visible():
        print(f"Settings btn: '{s.text_content()}'")

# Check textarea
ta = page.locator("textarea[placeholder*='今天']")
print(f"Textarea visible: {ta.is_visible()}")

browser.close()
p.stop()