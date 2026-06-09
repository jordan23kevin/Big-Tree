import json, time, subprocess, ctypes, websocket
from ctypes import wintypes

user32 = ctypes.windll.user32

# Get CDP target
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

# Set viewport for right-half screen
cmd("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1399, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# HARD ROUTE: Use CDP mouse click on the 参考图 button
# Find its position first
pos = js("""
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    if(!el) return 'not_found';
    var r = el.getBoundingClientRect();
    return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
})()
""")
print(f"Ref btn pos: {pos}")

if pos and pos != 'not_found':
    p = json.loads(pos)
    # CDP mouse click
    cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":p['x'],"y":p['y'],"button":"left","clickCount":1})
    time.sleep(0.05)
    cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p['x'],"y":p['y'],"button":"left","clickCount":1})
    time.sleep(1)
    
    # Find 从本地上传图片 position
    pos2 = js("""
    (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){
            return e.offsetParent && e.textContent.trim() === '从本地上传图片';
        });
        if(!el) return 'not_found';
        var r = el.getBoundingClientRect();
        return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
    })()
    """)
    print(f"Upload btn pos: {pos2}")
    
    if pos2 and pos2 != 'not_found':
        p2 = json.loads(pos2)
        cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":p2['x'],"y":p2['y'],"button":"left","clickCount":1})
        time.sleep(0.05)
        cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p2['x'],"y":p2['y'],"button":"left","clickCount":1})
        time.sleep(1.5)
        
        # File dialog - paste path
        path = r"D:\Semems\2印花\ai\1.png"
        subprocess.run(['powershell', '-Command', f'Set-Clipboard -Value "{path}"'], capture_output=True, timeout=5)
        
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        found = [None]
        
        def enum(hwnd, lparam):
            if not user32.IsWindowVisible(hwnd): return True
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            t = buf.value
            if ('打开' in t or 'Open' in t) and user32.IsWindowVisible(hwnd):
                rect = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(rect))
                if rect.right - rect.left > 300:
                    found[0] = hwnd
                    return False
            return True
        
        for i in range(15):
            user32.EnumWindows(WNDENUMPROC(enum), 0)
            if found[0]:
                break
            time.sleep(0.2)
        
        hwnd = found[0]
        print(f"Dialog: {hwnd}")
        
        if hwnd:
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.15)
            # New dialog = just Ctrl+V + Enter
            user32.keybd_event(0x11, 0, 0, 0); time.sleep(0.02)
            user32.keybd_event(0x56, 0, 0, 0); time.sleep(0.02)
            user32.keybd_event(0x56, 0, 2, 0); time.sleep(0.02)
            user32.keybd_event(0x11, 0, 2, 0); time.sleep(0.05)
            user32.keybd_event(0x0D, 0, 0, 0); time.sleep(0.03)
            user32.keybd_event(0x0D, 0, 2, 0)
            print("Path submitted!")
            time.sleep(3)
            
            # Verify - check for new thumbnail
            r = js("""
            (function(){
                var imgs = Array.from(document.querySelectorAll('img')).filter(function(i){
                    return i.offsetParent && i.complete && i.naturalWidth > 0;
                });
                var panel = imgs.filter(function(i){
                    var r = i.getBoundingClientRect();
                    return r.y > 100 && r.y < 1300;
                });
                return 'Panel imgs: ' + panel.length + ', sizes: ' + panel.map(function(i){return i.naturalWidth + 'x' + i.naturalHeight + '@' + Math.round(i.getBoundingClientRect().y)}).join(', ');
            })()
            """)
            print(f"Verify: {r}")

ws.close()