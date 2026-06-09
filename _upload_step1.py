import json, time, subprocess, ctypes, websocket
from ctypes import wintypes

user32 = ctypes.windll.user32
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

# CDP connect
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

cmd("Emulation.setDeviceMetricsOverride", {"width": 2560, "height": 1400, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Click 参考图 button via JS
print("1. Clicking 参考图...")
r = js("""
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    if(el) { el.click(); return 'clicked'; }
    return 'not_found';
})()
""")
print(f"   Result: {r}")
time.sleep(1.5)

# Check for 从本地上传图片 
has_upload = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.textContent.trim() === '从本地上传图片';
}).length
""")
print(f"2. Has 从本地上传图片: {has_upload}")

if has_upload and int(has_upload) > 0:
    # Click via JS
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
    
    print(f"3. Dialog HWND: {found[0]}")
    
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
        print("4. Path submitted, waiting for upload...")
        time.sleep(3)
        
        # Verify
        verify = js("""
        (function(){
            var imgs = Array.from(document.querySelectorAll('img')).filter(function(i){
                return i.offsetParent && i.complete;
            });
            var thumbs = imgs.filter(function(i){
                var r = i.getBoundingClientRect();
                return r.y > 200 && r.y < 1200 && r.width > 30 && r.width < 200;
            });
            return 'Total: ' + imgs.length + ', thumbs: ' + thumbs.length;
        })()
        """)
        print(f"5. Verify: {verify}")
else:
    print("从本地上传图片 not found - checking alternative upload methods...")
    # Check what's around 参考图 area
    info = js("""
    (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){
            return e.offsetParent && e.textContent.trim() === '参考图';
        });
        if(!el) return 'no_ref_btn';
        var parent = el.parentElement;
        var allTexts = Array.from(parent.querySelectorAll('*')).filter(function(e){
            return e.offsetParent && e.children.length === 0 && e.textContent.trim().length > 0 && e.textContent.trim().length < 30;
        }).map(function(e){return e.textContent.trim()});
        return 'Parent texts: ' + allTexts.join(' | ');
    })()
    """)
    print(f"   {info}")

ws.close()