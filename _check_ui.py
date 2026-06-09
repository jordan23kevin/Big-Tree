import json, time, subprocess, websocket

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

# Check for file inputs, drag-drop areas, and the full upload UI
info = js("""
(function(){
    var result = {};
    // Check file inputs
    var fileInputs = document.querySelectorAll('input[type="file"]');
    result.fileInputs = fileInputs.length;
    
    // Check all buttons text
    var btns = Array.from(document.querySelectorAll('button')).filter(function(b){return b.offsetParent}).map(function(b){return b.textContent.trim()}).filter(function(t){return t.length > 0});
    result.buttons = btns.slice(0,15);
    
    // Check all input elements
    var inputs = Array.from(document.querySelectorAll('input')).map(function(i){return i.type + ':' + (i.placeholder||'') + (i.accept||'')});
    result.inputs = inputs.slice(0,10);
    
    // Check the area around the 参考图 button for popups/dialogs
    var dialogs = document.querySelectorAll('[role="dialog"], [role="menu"], [role="listbox"], dialog');
    result.dialogs = dialogs.length;
    
    // Check for 上传 text
    var uploadTexts = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.textContent.toLowerCase().includes('上传') && e.textContent.trim().length < 20;
    }).map(function(e){return e.textContent.trim()});
    result.uploadTexts = uploadTexts.slice(0,10);
    
    // Check the parent structure around 参考图
    result.refParent = (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){return e.offsetParent && e.textContent.trim() === '参考图'});
        if(!el) return 'not_found';
        var p = el.parentElement;
        return p.tagName + ' has ' + p.children.length + ' children';
    })();
    
    return JSON.stringify(result);
})()
""")
print(f"Info: {info}")

ws.close()