import json, time, websocket, subprocess, ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32

# Split terminal to the left
found = [None]
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

def enum_terms(hwnd, lparam):
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    t = buf.value
    # Terminal window names
    if t and ('PowerShell' in t or 'Terminal' in t or 'MINGW' in t or 'hermes' in t.lower()):
        found[0] = hwnd
        return False
    return True

user32.EnumWindows(WNDENUMPROC(enum_terms), 0)
term_hwnd = found[0]
print(f"Terminal HWND: {term_hwnd}")
if term_hwnd:
    user32.SetForegroundWindow(term_hwnd)
    time.sleep(0.3)
    user32.keybd_event(0x5B, 0, 0, 0)
    time.sleep(0.08)
    user32.keybd_event(0x25, 0, 0, 0)  # Left
    time.sleep(0.08)
    user32.keybd_event(0x25, 0, 2, 0)
    time.sleep(0.08)
    user32.keybd_event(0x5B, 0, 2, 0)
    time.sleep(0.8)
    rect = wintypes.RECT()
    user32.GetWindowRect(term_hwnd, ctypes.byref(rect))
    print(f"Terminal: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")

# Now proceed with Lovart upload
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

# Set viewport for split chrome
send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1399, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Step 1: Click "参考图" to open upload options
print("\n--- Clicking 参考图 ---")
send("Runtime.evaluate", {"expression": """
(function(){
    var el = Array.from(document.querySelectorAll('span, div, button')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    if(el) { el.click(); return 'clicked'; }
    return 'not_found';
})()
"""})
time.sleep(1)

# Check what appeared
options = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.children.length === 0 && e.textContent.trim().length > 0 && e.textContent.trim().length < 25;
}).map(function(e){return e.textContent.trim()}).join(' | ')
""")
print(f"After 参考图 click: {options[:400]}")

# Step 2: Click "从本地上传图片"
print("\n--- Clicking 从本地上传图片 ---")
send("Runtime.evaluate", {"expression": """
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '从本地上传图片';
    });
    if(el) { el.click(); return 'clicked'; }
    return 'not_found';
})()
"""})
time.sleep(1.5)

# Step 3: Wait for native file dialog and paste path
print("\n--- Sending file path to native dialog ---")
path = r"D:\Semems\2印花\ai\1.png"
subprocess.run(['powershell', '-Command', f'Set-Clipboard -Value "{path}"'], capture_output=True, timeout=5)

# Look for dialog
found_dlg = [None]
def enum_dlg(hwnd, lparam):
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    t = buf.value
    if user32.IsWindowVisible(hwnd) and ('打开' in t or 'Open' in t):
        rect = wintypes.RECT()
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
        if rect.right - rect.left > 300:
            found_dlg[0] = hwnd
            return False
    return True

for i in range(10):
    user32.EnumWindows(WNDENUMPROC(enum_dlg), 0)
    if found_dlg[0]:
        break
    time.sleep(0.3)

hwnd = found_dlg[0]
print(f"Dialog HWND: {hwnd}")
if hwnd:
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.15)
    # New dialog - just Ctrl+V + Enter
    user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.02)
    user32.keybd_event(0x56, 0, 0, 0); time.sleep(0.02)
    user32.keybd_event(0x56, 0, 2, 0); time.sleep(0.02)
    user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.08)
    user32.keybd_event(0x0D, 0, 0, 0); time.sleep(0.03)
    user32.keybd_event(0x0D, 0, 2, 0)
    print("Path sent")
    time.sleep(3)

# Step 4: Verify upload
print("\n--- Verifying upload ---")
upload_check = js("""
(function(){
    var imgs = Array.from(document.querySelectorAll('img')).filter(function(i){
        return i.offsetParent && i.complete && i.naturalWidth > 0;
    });
    // Look for thumbnail-like images (small, in the right panel)
    var thumbs = imgs.filter(function(i){
        var r = i.getBoundingClientRect();
        return r.width > 30 && r.width < 120 && r.y > 100;
    });
    if(thumbs.length > 0) {
        return 'ok: ' + thumbs.length + ' thumbs, first w=' + thumbs[0].naturalWidth + ' h=' + thumbs[0].naturalHeight;
    }
    var all = imgs.map(function(i){return Math.round(i.getBoundingClientRect().width) + 'x' + Math.round(i.getBoundingClientRect().height) + ' y=' + Math.round(i.getBoundingClientRect().y)}).join(', ');
    return 'no_thumbs. All imgs: ' + all;
})()
""")
print(f"Upload check: {upload_check}")

ws.close()