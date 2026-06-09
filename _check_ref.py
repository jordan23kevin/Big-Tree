import json, time, websocket, subprocess, ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32

result = subprocess.run(["curl", "-s", "http://localhost:9222/json"], capture_output=True, text=True, timeout=10)
targets = json.loads(result.stdout)
canvas_target = next((t for t in targets if 'canvas' in t.get('url','') and 'projectId' in t.get('url','')), None)

ws_url = canvas_target['webSocketDebuggerUrl']
ws = websocket.create_connection(ws_url, timeout=10)
msg_id = 1
recv_buf = []

def send(m, p=None):
    global msg_id
    ws.send(json.dumps({"id": msg_id, "method": m, "params": p or {}}))
    msg_id += 1

def drain():
    """Drain all pending messages"""
    import select
    while True:
        r, _, _ = select.select([ws], [], [], 0.1)
        if r:
            recv_buf.append(ws.recv())
        else:
            break

def js(expr):
    drain()  # clear stale messages
    send("Runtime.evaluate", {"expression": expr, "returnByValue": True})
    time.sleep(0.5)
    for _ in range(10):
        msg = recv_buf.pop(0) if recv_buf else json.loads(ws.recv())
        if msg.get('id') == msg_id - 1:
            val = msg.get('result', {}).get('result', {}).get('value', '')
            if val:
                return val
    return 'timeout'

send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1399, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Step 1: Click 参考图 to open options
print("=== Clicking 参考図 ===")
send("Runtime.evaluate", {"expression": """
(function(){
    var el = Array.from(document.querySelectorAll('span, div, button, p, li')).find(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    });
    if(el) { el.click(); return 'clicked'; }
    return 'not_found';
})()
"""})
time.sleep(1.5)

# Check what options appeared
opts = js("""
(function(){
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.children.length === 0 && e.textContent.trim().length > 0 && e.textContent.trim().length < 30;
    });
    var seen = {};
    var items = [];
    all.forEach(function(e){
        var t = e.textContent.trim();
        if(!seen[t]) { seen[t]=true; items.push(t); }
    });
    return items.join(' | ');
})()
""")
print(f"Visible texts: {opts}")

# Check if "从本地上传图片" is visible
has_upload = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.textContent.trim() === '从本地上传图片';
}).length
""")
print(f"Has 从本地上传图片: {has_upload}")

ws.close()