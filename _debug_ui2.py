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

send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1450, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.5)

# Get all visible buttons with full position info
btns = js("""
Array.from(document.querySelectorAll('button')).filter(function(b){
    return b.offsetParent;
}).map(function(b){
    var r = b.getBoundingClientRect();
    return JSON.stringify({text: b.textContent.trim().slice(0,40), x: Math.round(r.x), y: Math.round(r.y), w: Math.round(r.width), h: Math.round(r.height)});
}).join('\\n')
""")
print(f"BUTTONS:\n{btns}")

# Check if there are multiple settings-like buttons
model = js("""
Array.from(document.querySelectorAll('button')).filter(function(b){
    return b.offsetParent && b.getBoundingClientRect().y > 1300;
}).map(function(b){
    return '(' + Math.round(b.getBoundingClientRect().x) + ',' + Math.round(b.getBoundingClientRect().y) + ') ' + b.textContent.trim().slice(0,50);
}).join(' | ')
""")
print(f"\nBottom buttons: {model}")

ws.close()