"""Use existing pages and click project properly"""
import json, time, subprocess
from playwright.sync_api import sync_playwright

resp = subprocess.run(["curl","-s","http://localhost:9222/json/version"], capture_output=True, text=True, timeout=10)
info = json.loads(resp.stdout)

p = sync_playwright().start()
browser = p.chromium.connect_over_cdp(info['webSocketDebuggerUrl'])

# Use existing pages instead of creating new ones
pages = browser.contexts[0].pages
if not pages:
    page = browser.contexts[0].new_page()
else:
    page = pages[0]

print(f"Current URL: {page.url[:80]}")
print(f"Title: {page.title()[:50]}")

# If on projects page, find and click a project
if 'projects' in page.url:
    # Get all clickable project elements
    links = page.locator('a[href*="canvas"]')
    count = links.count()
    print(f"Canvas links: {count}")
    
    if count > 0:
        # Click the first one
        links.first.click()
        time.sleep(5)
        print(f"After click: {page.url[:80]}")
    else:
        # Try finding text elements
        cards = page.locator("text=Untitled")
        print(f"Untitled count: {cards.count()}")
        
        if cards.count() > 0:
            # Click the most recent one
            cards.first.click()
            time.sleep(5)
            print(f"After Untitled click: {page.url[:80]}")
elif 'canvas' in page.url:
    print("Already on canvas!")
else:
    print("Navigating to projects...")
    page.goto("https://www.lovart.ai/zh/projects", wait_until="domcontentloaded")
    time.sleep(3)
    print(f"Now at: {page.url[:80]}")

browser.close()
p.stop()