import json, time, subprocess, ctypes, websocket
from ctypes import wintypes

user32 = ctypes.windll.user32
WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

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

# Step 1: CDP mouse click 参考图
print("1. Finding 参考图 position...")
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
print(f"   参考图 at: {pos}")

if pos and pos != 'not_found':
    p = json.loads(pos)
    # CDP mouse click
    cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":p['x'],"y":p['y'],"button":"left","clickCount":1})
    time.sleep(0.05)
    cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p['x'],"y":p['y'],"button":"left","clickCount":1})
    time.sleep(1.5)
    
    # Check for 从本地上传图片
    has = js("Array.from(document.querySelectorAll('*')).filter(e => e.offsetParent && e.textContent.trim() === '从本地上传图片').length")
    print(f"2. 从本地上传图片 visible: {has}")
    
    if has and int(has) > 0:
        # Find its position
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
        print(f"   从本地上传图片 at: {pos2}")
        
        if pos2 and pos2 != 'not_found':
            p2 = json.loads(pos2)
            cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":p2['x'],"y":p2['y'],"button":"left","clickCount":1})
            time.sleep(0.05)
            cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p2['x'],"y":p2['y'],"button":"left","clickCount":1})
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
            
            print(f"3. Dialog: {found[0]}")
            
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
                print("4. Submitted!")
                time.sleep(3)
                
                verify = js("""
                (function(){
                    var imgs = Array.from(document.querySelectorAll('img')).filter(function(i){
                        return i.offsetParent && i.complete;
                    });
                    return 'Total imgs: ' + imgs.length;
                })()
                """)
                print(f"5. Verify: {verify}")
    else:
        # Try clicking via JS click() on the 参考图 button's parent
        print("CDP click didn't trigger either, trying JS on parent...")
        alt = js("""
        (function(){
            var el = Array.from(document.querySelectorAll('*')).find(function(e){
                return e.offsetParent && e.textContent.trim() === '参考图';
            });
            if(!el) return 'no_el';
            // Try clicking parent
            var p = el.closest('button') || el.closest('[role=button]') || el.parentElement;
            if(p && p.click) { p.click(); return 'clicked_parent'; }
            return 'no_parent';
        })()
        """)
        print(f"   Alternative: {alt}")

ws.close()