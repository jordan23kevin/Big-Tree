import json, time, websocket, subprocess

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

# Set large viewport so bottom elements are clearly visible
send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1600, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.5)

# Find ALL elements that contain "中" or "1:1" and have offsetParent
elems = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && (e.textContent.includes('中') || e.textContent.includes('1:1'));
}).map(function(e){
    var r = e.getBoundingClientRect();
    return e.tagName + ':' + e.textContent.trim().slice(0,20) + ' at (' + Math.round(r.x) + ',' + Math.round(r.y) + ') ' + r.width + 'x' + r.height + ' children=' + e.children.length;
}).join('\\n')
""")
print(f"Settings candidates:\n{elems}\n")

# Try clicking via Runtime.evaluate.click()
send("Runtime.evaluate", {"expression": """
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '中 · 1:1 · 1 img';
    });
    if(el) {
        el.click();
        return 'clicked';
    }
    // Try partial match
    var e2 = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim().includes('1:1') && e.textContent.trim().includes('中');
    });
    if(e2) { e2.click(); return 'clicked_v2'; }
    return 'not_found';
})()
"""})
time.sleep(1.5)

# Check panel state
after = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.children.length === 0 && e.textContent.trim().length > 0 && e.textContent.trim().length < 30;
}).map(function(e){return e.textContent.trim()}).join(' | ')
""")
print(f"After JS click: {after[:500]}")

# Find GPT Image 2
gpt2 = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && (e.textContent.trim() === 'GPT Image 2' || e.textContent.includes('GPT Image 2'));
}).map(function(e){
    var r = e.getBoundingClientRect();
    return e.textContent.trim().slice(0,20) + ' at (' + Math.round(r.x) + ',' + Math.round(r.y) + ')';
}).join(' | ')
""")
print(f"GPT Image 2: {gpt2}")

ws.close()