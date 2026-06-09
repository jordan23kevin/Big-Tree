import json, time, subprocess

# Get targets
resp = subprocess.run(["curl", "-s", "http://localhost:9222/json"], capture_output=True, text=True, timeout=10)
targets = json.loads(resp.stdout)
t = next((t for t in targets if 'canvas' in t.get('url','') and 'projectId' in t.get('url','')), None)
ws_url = t['webSocketDebuggerUrl']

import websocket
ws = websocket.create_connection(ws_url, timeout=10)
mid = 0

def cmd(method, params=None):
    global mid
    if params is None: params = {}
    mid += 1
    ws.send(json.dumps({"id": mid, "method": method, "params": params}))

def wait(expect_id=None, timeout=5):
    import select
    start = time.time()
    while time.time() - start < timeout:
        r, _, _ = select.select([ws], [], [], 0.05)
        if r:
            msg = json.loads(ws.recv())
            if msg.get('id') == expect_id:
                return msg
    return None

def js_get(expr):
    cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True})
    resp = wait(mid)
    if resp:
        return resp.get('result', {}).get('result', {}).get('value', '')
    return 'timeout'

# Set viewport
cmd("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1399, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.5)

# Click 参考图 via JS
print("1. Clicking 参考图...")
cmd("Runtime.evaluate", {"expression": """
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    if(el) { el.click(); return 'clicked'; }
    return 'not_found';
})()
"""})
time.sleep(1.5)

# Check dialog open
print("2. Checking for 从本地上传图片...")
has = js_get("Array.from(document.querySelectorAll('*')).filter(e => e.offsetParent && e.textContent.trim() === '从本地上传图片').length")
print(f"  Has upload btn: {has}")

if has and int(has) > 0:
    # Click it
    print("3. Clicking 从本地上传图片...")
    cmd("Runtime.evaluate", {"expression": """
    Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '从本地上传图片';
    }).click()
    """})
    time.sleep(1)
    
    # Now file dialog should appear. Use Win API
    import ctypes
    user32 = ctypes.windll.user32
    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.wintypes.BOOL, ctypes.wintypes.HWND, ctypes.wintypes.LPARAM)
    
    path = r"D:\Semems\2印花\ai\1.png"
    subprocess.run(['powershell', '-Command', f'Set-Clipboard -Value "{path}"'], capture_output=True, timeout=5)
    
    found = [None]
    def enum(hwnd, lparam):
        if not user32.IsWindowVisible(hwnd): return True
        buf = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, buf, 256)
        if '打开' in buf.value or 'Open' in buf.value:
            found[0] = hwnd
            return False
        return True
    
    for i in range(15):
        user32.EnumWindows(WNDENUMPROC(enum), 0)
        if found[0]:
            break
        time.sleep(0.2)
    
    hwnd = found[0]
    print(f"  Dialog HWND: {hwnd}")
    
    if hwnd:
        user32.SetForegroundWindow(hwnd)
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
        
        # Verify upload
        print("4. Verifying upload...")
        thumbs = js_get("""
        (function(){
            var imgs = Array.from(document.querySelectorAll('img')).filter(function(i){
                return i.offsetParent && i.complete && i.naturalWidth > 0;
            });
            var ref = imgs.filter(function(i){
                var r = i.getBoundingClientRect();
                return r.y > 100 && r.y < 1300;
            });
            if(ref.length === 0) return 'no_imgs';
            return 'found ' + ref.length + ' imgs in panel';
        })()
        """)
        print(f"  {thumbs}")

ws.close()