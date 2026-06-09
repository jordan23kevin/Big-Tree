import json, time, websocket, sys, subprocess

# Use curl to get targets (Python urllib gets 502 on CDP endpoint)
result = subprocess.run(["curl", "-s", "http://localhost:9222/json"], capture_output=True, text=True, timeout=10)
targets = json.loads(result.stdout)

canvas_target = None
for t in targets:
    if 'canvas' in t.get('url', '') and 'projectId' in t.get('url', ''):
        canvas_target = t
        break

if not canvas_target:
    for t in targets:
        if 'lovart' in t.get('url', '') or 'Lovart' in t.get('title', ''):
            canvas_target = t
            break

if not canvas_target:
    print("NO_CANVAS_TARGET")
    for t in targets:
        print(f"  [{t['id'][:8]}] {t['title'][:50]} - {t['url'][:60]}")
    sys.exit(1)

print(f"Target: {canvas_target['title']}")
print(f"URL: {canvas_target['url'][:80]}")

ws_url = canvas_target['webSocketDebuggerUrl']
ws = websocket.create_connection(ws_url, timeout=10)
msg_id = 1

def send(method, params=None):
    global msg_id
    if params is None:
        params = {}
    ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))
    msg_id += 1

def recv():
    return json.loads(ws.recv())

# Check canvas page state
send("Runtime.evaluate", {
    "expression": """
(function(){
    var btns = Array.from(document.querySelectorAll('button'));
    var texts = btns.filter(function(b){return b.offsetParent}).map(function(b){return b.textContent.trim()}).filter(function(t){return t.length > 0});
    var genImgs = Array.from(document.querySelectorAll('img')).filter(function(i){
        return i.offsetParent && i.src && i.complete && i.naturalWidth > 0;
    });
    var ta = document.querySelector('textarea');
    var taInfo = ta ? ('placeholder=' + (ta.placeholder || 'none') + ' val_len=' + ta.value.length) : 'no_textarea';
    var refArea = Array.from(document.querySelectorAll('span, div')).filter(function(e){
        return e.offsetParent && e.textContent.trim() === '参考图';
    }).length;
    return JSON.stringify({
        buttons: texts.slice(0,25),
        genImgCount: genImgs.length,
        textarea: taInfo,
        hasRefBtn: refArea > 0
    });
})()
""", "returnByValue": True
})
time.sleep(0.5)
r = recv()
print(f"STATE: {r.get('result',{}).get('result',{}).get('value','NO_VALUE')}")

# Check settings button
send("Runtime.evaluate", {
    "expression": """
Array.from(document.querySelectorAll('button')).filter(function(b){
    return b.offsetParent && (b.textContent.includes('K') || b.textContent.includes('img') || b.textContent.includes('GPT') || b.textContent.includes('低') || b.textContent.includes('中'));
}).map(function(b){return b.textContent.trim()}).join(' | ')
""", "returnByValue": True
})
time.sleep(0.3)
r2 = recv()
print(f"SETTINGS: {r2.get('result',{}).get('result',{}).get('value','none')}")

ws.close()