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
    for _ in range(10):
        r = recv()
        result_val = r.get('result', {}).get('result', {}).get('value', '')
        if result_val:
            return result_val
    return 'timeout'

# Check current state
r1 = js("document.title")
print(f"Title: {r1}")

r2 = js("""
Array.from(document.querySelectorAll('button')).filter(b => b.offsetParent).map(b =>
  b.textContent.trim() + '[' + Math.round(b.getBoundingClientRect().y) + ']'
).filter(t => t.length > 0).join(' | ')
""")
print(f"Buttons:\n{r2}")

# Check for uploaded thumbnail
r3 = js("""
(function(){
    var imgs = Array.from(document.querySelectorAll('img')).filter(i => i.offsetParent && i.complete);
    var thums = imgs.filter(i => {
        var r = i.getBoundingClientRect();
        return r.width > 30 && r.width < 200 && r.y > 50 && r.y < 1200;
    });
    if (thums.length === 0) return 'no_thumbs';
    return thums.length + ' thumbs: ' + thums.map(i => 
        i.naturalWidth + 'x' + i.naturalHeight + ' y=' + Math.round(i.getBoundingClientRect().y)
    ).join(', ');
})()
""")
print(f"Thumbnails: {r3}")

ws.close()