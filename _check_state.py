"""Check current Lovart page state"""
import json, time, subprocess
from playwright.sync_api import sync_playwright

resp = subprocess.run(["curl","-s","http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)

p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])
page = browser.contexts[0].pages[0]
page.set_viewport_size({"width": 2560, "height": 1400})
time.sleep(0.5)

url = page.url
title = page.title()
print(f"URL: {url[:80]}")
print(f"Title: {title[:50]}")

# Check visible elements
btns = page.locator("button").all_text_contents()
visible_btns = [t.strip() for t in btns if t.strip()]
print(f"Buttons ({len(visible_btns)}): {' | '.join(visible_btns[:20])}")

# Check if right panel exists
right = page.locator('[class*="right-panel"], [class*="panel"]').first
print(f"Right panel visible: {right.is_visible() if right else 'no element'}")

# Check for textarea
ta = page.locator("textarea[placeholder*='今天']")
print(f"Textarea visible: {ta.is_visible()}")

browser.close()
p.stop()