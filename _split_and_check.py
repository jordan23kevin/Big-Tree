import json, time, websocket, subprocess, ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32

# Step 1: Find Chrome window and split it right
found = [None]
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

def enum_proc_chrome(hwnd, lparam):
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    t = buf.value
    if t and 'chrome' in t.lower() and 'dev' not in t.lower() and len(t) > 3:
        found[0] = hwnd
        return False
    return True

user32.EnumWindows(WNDENUMPROC(enum_proc_chrome), 0)
chrome_hwnd = found[0]
print(f"Chrome HWND: {chrome_hwnd}")

if chrome_hwnd:
    # Activate Chrome then Win+Right
    user32.SetForegroundWindow(chrome_hwnd)
    time.sleep(0.3)
    user32.keybd_event(0x5B, 0, 0, 0)  # Win down
    time.sleep(0.08)
    user32.keybd_event(0x27, 0, 0, 0)  # Right down
    time.sleep(0.08)
    user32.keybd_event(0x27, 0, 2, 0)  # Right up
    time.sleep(0.08)
    user32.keybd_event(0x5B, 0, 2, 0)  # Win up
    time.sleep(1)
    
    # Verify position
    rect = wintypes.RECT()
    user32.GetWindowRect(chrome_hwnd, ctypes.byref(rect))
    print(f"Chrome after split: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")

# Step 2: Now check model config
result = subprocess.run(["curl", "-s", "http://localhost:9222/json"], capture_output=True, text=True, timeout=10)
targets = json.loads(result.stdout)
canvas_target = next((t for t in targets if 'canvas' in t.get('url','') and 'projectId' in t.get('url','')), None)

ws_url = canvas_target['webSocketDebuggerUrl']
ws = websocket.create_connection(ws_url, timeout=10)
msg_id = 1

def send(m, p=None):
    global msg_id
    ws.send(json.dumps({"id": msg_id, "method": m, "params": p or {}}))
    msg_id += 1

def recv():
    return json.loads(ws.recv())

def js(expr):
    send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
    time.sleep(0.3)
    r = recv()
    return r.get('result',{}).get('result',{}).get('value','')

# Set viewport for split screen (right half = ~1278 wide)
send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1600, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Check current bottom buttons
btns = js("""
Array.from(document.querySelectorAll('button')).filter(function(b){
    return b.offsetParent && b.getBoundingClientRect().y > 1300;
}).map(function(b){
    return b.textContent.trim().slice(0,40);
}).join(' | ')
""")
print(f"\nBottom buttons: {btns}")

# Check credits
cred = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.getBoundingClientRect().y < 50 && e.textContent.trim().match(/^\\d+$/);
}).map(function(e){return e.textContent.trim()}).join(',')
""")
print(f"Credits: {cred}")

# Check if GPT Image 2 is already set
has_gpt = js("""
Array.from(document.querySelectorAll('button')).filter(function(b){
    return b.offsetParent && b.textContent.includes('GPT');
}).length > 0
""")
print(f"Has GPT btn: {has_gpt}")

ws.close()