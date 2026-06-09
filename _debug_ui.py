import json, time, websocket, subprocess

result = subprocess.run(["curl", "-s", "http://localhost:9222/json"], capture_output=True, text=True, timeout=10)
targets = json.loads(result.stdout)
canvas_target = next((t for t in targets if 'canvas' in t.get('url','') and 'projectId' in t.get('url','')), 
                     next((t for t in targets if 'Lovart' in t.get('title','')), None))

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
    time.sleep(0.4)
    r = recv()
    return r.get('result',{}).get('result',{}).get('value','')

# Set viewport
send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1450, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.5)

# Debug: get ALL visible text content with positions
dump = js("""
(function(){
    var all = Array.from(document.querySelectorAll('button, span, div, a')).filter(function(e){
        return e.offsetParent && e.textContent.trim().length > 0;
    });
    var seen = {};
    var items = [];
    all.forEach(function(e){
        var t = e.textContent.trim();
        if(t.length > 50) return;
        if(seen[t]) return;
        seen[t] = true;
        if(t.length > 0) items.push(t);
    });
    return items.slice(0,40).join(' | ');
})()
""")
print(f"ALL visible texts: {dump}")

# Find buttons with their full text
btn_dump = js("""
Array.from(document.querySelectorAll('button')).filter(function(b){
    return b.offsetParent;
}).map(function(b){
    return b.textContent.trim() + ' [y=' + Math.round(b.getBoundingClientRect().y) + ']';
}).join(' | ')
""")
print(f"BUTTONS: {btn_dump}")

# Find elements containing "img"
img_els = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.textContent.trim().includes('img');
}).map(function(e){
    return e.textContent.trim() + ' [' + e.tagName + ' y=' + Math.round(e.getBoundingClientRect().y) + ']';
}).join(' | ')
""")
print(f"IMG elements: {img_els}")

ws.close()