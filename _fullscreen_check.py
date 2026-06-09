import json, time, subprocess, ctypes, websocket
from ctypes import wintypes

user32 = ctypes.windll.user32

# First make Chrome truly fullscreen (F11)
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
chrome = [None]
def find_chrome(hwnd, lp):
    if not user32.IsWindowVisible(hwnd): return True
    buf = ctypes.create_unicode_buffer(256)
    user32.GetWindowTextW(hwnd, buf, 256)
    t = buf.value
    if 'Lovart' in t and 'dev' not in t.lower():
        chrome[0] = hwnd
        return False
    return True
user32.EnumWindows(WNDENUMPROC(find_chrome), 0)

if chrome[0]:
    user32.SetForegroundWindow(chrome[0])
    time.sleep(0.5)
    # F11
    user32.keybd_event(0x7A, 0, 0, 0); time.sleep(0.05)
    user32.keybd_event(0x7A, 0, 2, 0); time.sleep(1)
    rect = wintypes.RECT()
    user32.GetWindowRect(chrome[0], ctypes.byref(rect))
    print(f"Fullscreen: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")

# Now CDP connection
resp = subprocess.run(["curl", "-s", "http://localhost:9222/json"], capture_output=True, text=True, timeout=10)
targets = json.loads(resp.stdout)
t = next((t for t in targets if 'canvas' in t.get('url','') and 'projectId' in t.get('url','')), None)
ws = websocket.create_connection(t['webSocketDebuggerUrl'], timeout=10)
mid = 0

def cmd(method, params=None):
    global mid
    mid += 1
    ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))

def wait_for(expect_id, timeout=5):
    import select
    start = time.time()
    while time.time() - start < timeout:
        r, _, _ = select.select([ws], [], [], 0.05)
        if r:
            m = json.loads(ws.recv())
            if m.get('id') == expect_id:
                return m
    return None

def js(expr):
    cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True})
    r = wait_for(mid)
    return r.get('result',{}).get('result',{}).get('value','') if r else 'timeout'

cmd("Emulation.setDeviceMetricsOverride", {"width": 2560, "height": 1440, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Check UI structure
print("\n=== UI Structure ===")
info = js("""
(function(){
    var result = {};
    var btns = Array.from(document.querySelectorAll('button')).filter(function(b){return b.offsetParent}).map(function(b){return b.textContent.trim()}).filter(function(t){return t.length > 0});
    result.buttons = btns.slice(0,20);
    var fileInputs = document.querySelectorAll('input[type="file"]');
    result.fileInputs = fileInputs.length;
    result.dialogs = document.querySelectorAll('[role="dialog"], dialog').length;
    var uploadTexts = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.textContent.toLowerCase().includes('上传') && e.textContent.trim().length < 30;
    }).map(function(e){return e.textContent.trim()});
    result.uploadTexts = uploadTexts.slice(0,10);
    var btns_bottom = Array.from(document.querySelectorAll('button')).filter(function(b){
        return b.offsetParent && b.getBoundingClientRect().y > 1300;
    }).map(function(b){return b.textContent.trim().slice(0,30) + '[' + Math.round(b.getBoundingClientRect().y) + ']'});
    result.bottom = btns_bottom;
    return JSON.stringify(result);
})()
""")
print(f"{info}")

ws.close()