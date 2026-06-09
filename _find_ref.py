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

# Find 参考图 and nearby upload elements
ref = js("""
(function(){
    // Look for 参考图 anywhere
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    var refInfo = all.map(function(e){
        var r = e.getBoundingClientRect();
        return e.tagName + ' at (' + Math.round(r.x) + ',' + Math.round(r.y) + ') ' + r.width + 'x' + r.height;
    });
    
    // Also search broader - 上传, 添加图片 etc
    var uploadRelated = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.textContent.trim().length > 0 && e.textContent.trim().length < 20 &&
            (e.textContent.trim().includes('上传') || e.textContent.trim().includes('添加') || e.textContent.trim().includes('drag') || e.textContent.trim().includes('Drop'));
    }).map(function(e){
        return e.tagName + ':' + e.textContent.trim().slice(0,20);
    });
    
    // Look for buttons in the right panel (x > 2000 roughly)
    var rightPanel = Array.from(document.querySelectorAll('button')).filter(function(b){
        return b.offsetParent && b.getBoundingClientRect().x > 1900;
    }).map(function(b){
        var r = b.getBoundingClientRect();
        return b.textContent.trim() + '@(' + Math.round(r.x) + ',' + Math.round(r.y) + ')';
    });
    
    return JSON.stringify({ref: refInfo, upload: uploadRelated, right: rightPanel});
})()
""")
print(f"Reference area: {ref}")

ws.close()