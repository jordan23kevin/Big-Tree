import json, time, websocket, sys, subprocess

result = subprocess.run(["curl", "-s", "http://localhost:9222/json"], capture_output=True, text=True, timeout=10)
targets = json.loads(result.stdout)

canvas_target = None
for t in targets:
    if 'canvas' in t.get('url', '') and 'projectId' in t.get('url', ''):
        canvas_target = t
        break
if not canvas_target:
    for t in targets:
        if 'Lovart' in t.get('title', '') or 'lovart' in t.get('url', ''):
            canvas_target = t
            break

ws_url = canvas_target['webSocketDebuggerUrl']
ws = websocket.create_connection(ws_url, timeout=10)
msg_id = 1

def send(method, params=None):
    global msg_id
    if params is None: params = {}
    ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))
    msg_id += 1

def recv():
    return json.loads(ws.recv())

def eval_js(js):
    send("Runtime.evaluate", {"expression": js, "returnByValue": True})
    time.sleep(0.5)
    r = recv()
    return r.get('result', {}).get('result', {}).get('value', '')

# First check: how many generator images on canvas
gen_info = eval_js("""
(function(){
    var imgs = Array.from(document.querySelectorAll('img')).filter(function(i){
        return i.offsetParent && i.complete && i.naturalWidth > 0;
    });
    return JSON.stringify({
        total: imgs.length,
        srcs: imgs.map(function(i){ return (i.getAttribute('src')||'').slice(-40); }).slice(0,20)
    });
})()
""")
print(f"All images: {gen_info}")

# Check canvas shapes count
shapes = eval_js("""
(function(){
    var all = Array.from(document.querySelectorAll('*'));
    // Find generator shapes - look for the tldraw shape containers
    var canvases = document.querySelectorAll('canvas');
    return 'canvas_count=' + canvases.length + ' tldraw_shapes=' + 
        document.querySelectorAll('[class*="tl-container"]').length;
})()
""")
print(f"Canvas shapes: {shapes}")

ws.close()