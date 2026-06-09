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

# Set viewport tall enough
send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1450, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.5)

# Click "中 · 1:1 · 1 img" button at roughly (1047, 1417)
send("Input.dispatchMouseEvent", {"type":"mousePressed","x":1047,"y":1417,"button":"left","clickCount":1})
time.sleep(0.05)
send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":1047,"y":1417,"button":"left","clickCount":1})
time.sleep(1.5)

# Check what appeared after clicking
after = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.children.length === 0 && e.textContent.trim().length > 0 && e.textContent.trim().length < 30;
}).map(function(e){return e.textContent.trim()}).join(' | ')
""")
print(f"After click (first 500): {after[:500]}")

# Find GPT Image 2
gpt = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.textContent.trim() === 'GPT Image 2';
}).map(function(e){
    var r = e.getBoundingClientRect();
    return JSON.stringify({x:Math.round(r.x+r.width/2), y:Math.round(r.y+r.height/2)});
})
""")
print(f"GPT Image 2 positions: {gpt}")

ws.close()