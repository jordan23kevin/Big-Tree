import json, time, subprocess, ctypes, websocket
from ctypes import wintypes

user32 = ctypes.windll.user32

# First, maximize Chrome to fullscreen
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
    # Restore then maximize
    user32.ShowWindow(chrome[0], 9)  # SW_RESTORE
    time.sleep(0.2)
    user32.ShowWindow(chrome[0], 3)  # SW_MAXIMIZE
    time.sleep(0.5)
    rect = wintypes.RECT()
    user32.GetWindowRect(chrome[0], ctypes.byref(rect))
    print(f"Chrome maximized: ({rect.left},{rect.top})-({rect.right},{rect.bottom})")

# Connect CDP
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

# Set viewport for fullscreen
cmd("Emulation.setDeviceMetricsOverride", {"width": 2560, "height": 1440, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Step 1: Open ref options via JS click
print("1. Clicking 参考图 via JS...")
r = js("""
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    if(el) { el.click(); return 'clicked'; }
    return 'not_found';
})()
""")
print(f"  {r}")
time.sleep(1.5)

# Step 2: Check what's visible
items = js("""
(function(){
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.children.length === 0 && e.textContent.trim().length > 0 && e.textContent.trim().length < 30;
    });
    var seen = {};
    var result = [];
    all.forEach(function(e){
        var t = e.textContent.trim();
        if(!seen[t]) { seen[t]=true; result.push(t); }
    });
    return result.join(' | ');
})()
""")
print(f"  Visible: {items[:300]}")

# Step 3: Try to click 从本地上传图片
has = js("Array.from(document.querySelectorAll('*')).filter(e => e.offsetParent && e.textContent.trim() === '从本地上传图片').length")
print(f"2. Has 从本地上传图片: {has}")

if has and int(has) > 0:
    print("3. Clicking 从本地上传图片...")
    cmd("Runtime.evaluate", {"expression": """
    (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){
            return e.offsetParent && e.textContent.trim() === '从本地上传图片';
        });
        if(el) { el.click(); return 'clicked'; }
        return 'not_found';
    })()
    """})
    time.sleep(1.5)
    
    # File dialog
    path = r"D:\Semems\2印花\ai\1.png"
    subprocess.run(['powershell', '-Command', f'Set-Clipboard -Value "{path}"'], capture_output=True, timeout=5)
    
    found = [None]
    def enum_dlg(hwnd, lp):
        if not user32.IsWindowVisible(hwnd): return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        if '打开' in buf.value or 'Open' in buf.value:
            found[0] = hwnd
            return False
        return True
    
    for i in range(15):
        user32.EnumWindows(WNDENUMPROC(enum_dlg), 0)
        if found[0]:
            break
        time.sleep(0.2)
    
    print(f"  Dialog: {found[0]}")
    
    if found[0]:
        user32.SetForegroundWindow(found[0])
        time.sleep(0.15)
        # Ctrl+V
        user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.02)
        user32.keybd_event(0x56, 0, 0, 0); time.sleep(0.02)
        user32.keybd_event(0x56, 0, 2, 0); time.sleep(0.02)
        user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.05)
        # Enter
        user32.keybd_event(0x0D, 0, 0, 0); time.sleep(0.03)
        user32.keybd_event(0x0D, 0, 2, 0)
        print("  Path pasted!")
        time.sleep(3)
        
        # Verify
        verify = js("""
        (function(){
            var imgs = Array.from(document.querySelectorAll('img')).filter(function(i){
                return i.offsetParent && i.complete;
            });
            return 'Total imgs: ' + imgs.length;
        })()
        """)
        print(f"  Verify: {verify}")

ws.close()