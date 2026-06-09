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

cmd("Emulation.setDeviceMetricsOverride", {"width": 2560, "height": 1400, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Get the full DOM path and parents of 参考图
info = js("""
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    if(!el) return 'not_found';
    
    var chain = [];
    var curr = el;
    var depth = 0;
    while(curr && depth < 10) {
        var r = curr.getBoundingClientRect();
        var cname = (curr.className || '').slice(0,60);
        var onclick = curr.onclick ? 'HAS_ONCLICK' : (curr.getAttribute('onclick') ? 'HAS_ATTR_ONCLICK' : 'no_click');
        chain.push({
            tag: curr.tagName,
            class: cname,
            rect: Math.round(r.x)+','+Math.round(r.y)+' '+Math.round(r.width)+'x'+Math.round(r.height),
            click: onclick,
            text: curr.textContent.trim().slice(0,30)
        });
        curr = curr.parentElement;
        depth++;
    }
    return JSON.stringify(chain);
})()
""")
print(f"DOM chain:\n{json.dumps(json.loads(info), indent=2, ensure_ascii=False)}")

ws.close()