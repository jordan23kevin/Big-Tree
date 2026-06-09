import json, time, websocket, sys, subprocess

# Get targets via curl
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
    if params is None:
        params = {}
    ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))
    msg_id += 1
    time.sleep(0.2)

def recv():
    return json.loads(ws.recv())

def eval_js(js):
    send("Runtime.evaluate", {"expression": js, "returnByValue": True})
    time.sleep(0.5)
    r = recv()
    return r.get('result', {}).get('result', {}).get('value', '')

# Step 1: Find the settings button position (contains "中 · 1:1 · 1 img")
pos_js = """
(function(){
    var btn = Array.from(document.querySelectorAll('button')).find(function(b){
        return b.offsetParent && b.textContent.includes('中');
    });
    if(!btn) return 'not_found';
    var r = btn.getBoundingClientRect();
    return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
})()
"""
pos_str = eval_js(pos_js)
print(f"Settings btn pos: {pos_str}")

if pos_str and pos_str != 'not_found':
    pos = json.loads(pos_str)
    # Click settings button using CDP mouse
    send("Input.dispatchMouseEvent", {
        "type": "mousePressed", "x": pos['x'], "y": pos['y'], "button": "left", "clickCount": 1
    })
    time.sleep(0.1)
    send("Input.dispatchMouseEvent", {
        "type": "mouseReleased", "x": pos['x'], "y": pos['y'], "button": "left", "clickCount": 1
    })
    time.sleep(1)
    
    # Step 2: Check what's visible now (panel should be open)
    panel_state = eval_js("""
    (function(){
        var els = Array.from(document.querySelectorAll('*')).filter(function(e){
            return e.offsetParent && e.children.length === 0 && e.textContent.trim().length > 0 && e.textContent.trim().length < 25;
        }).map(function(e){return e.textContent.trim()});
        var unique = [];
        var seen = {};
        els.forEach(function(v){if(!seen[v]){seen[v]=true;unique.push(v);}});
        return JSON.stringify(unique.slice(0,30));
    })()
    """)
    print(f"Panel visible texts: {panel_state}")
    
    # Step 3: Find and click GPT Image 2
    gpt_pos = eval_js("""
    (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){
            return e.offsetParent && e.textContent.trim() === 'GPT Image 2' && e.children.length <= 1;
        });
        if(!el) return 'not_found';
        var r = el.getBoundingClientRect();
        return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
    })()
    """)
    print(f"GPT Image 2 pos: {gpt_pos}")
    
    if gpt_pos and gpt_pos != 'not_found':
        pos2 = json.loads(gpt_pos)
        send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": pos2['x'], "y": pos2['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.1)
        send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": pos2['x'], "y": pos2['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.8)
    
    # Step 4: Click "低" for quality
    low_pos = eval_js("""
    (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){
            return e.offsetParent && e.textContent.trim() === '低' && e.children.length === 0;
        });
        if(!el) return 'not_found';
        var r = el.getBoundingClientRect();
        return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
    })()
    """)
    print(f"低 pos: {low_pos}")
    
    if low_pos and low_pos != 'not_found':
        pos3 = json.loads(low_pos)
        send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": pos3['x'], "y": pos3['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.1)
        send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": pos3['x'], "y": pos3['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.5)
    
    # Step 5: Click "auto" for ratio
    auto_pos = eval_js("""
    (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){
            return e.offsetParent && e.textContent.trim() === 'auto' && e.children.length === 0;
        });
        if(!el) return 'not_found';
        var r = el.getBoundingClientRect();
        return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
    })()
    """)
    print(f"auto pos: {auto_pos}")
    
    if auto_pos and auto_pos != 'not_found':
        pos4 = json.loads(auto_pos)
        send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": pos4['x'], "y": pos4['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.1)
        send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": pos4['x'], "y": pos4['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.5)
    
    # Step 6: Click "1 img"
    oneimg_pos = eval_js("""
    (function(){
        var el = Array.from(document.querySelectorAll('*')).find(function(e){
            return e.offsetParent && e.textContent.trim() === '1 img' && e.children.length === 0;
        });
        if(!el) return 'not_found';
        var r = el.getBoundingClientRect();
        return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
    })()
    """)
    print(f"1 img pos: {oneimg_pos}")
    
    if oneimg_pos and oneimg_pos != 'not_found':
        pos5 = json.loads(oneimg_pos)
        send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": pos5['x'], "y": pos5['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.1)
        send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": pos5['x'], "y": pos5['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.5)
    
    # Step 7: Close panel by clicking canvas
    canvas_pos = eval_js("""
    (function(){
        var canvas = document.querySelector('canvas');
        if(!canvas) return 'no_canvas';
        var r = canvas.getBoundingClientRect();
        return JSON.stringify({x: Math.round(r.x + r.width/2), y: Math.round(r.y + r.height/2)});
    })()
    """)
    print(f"Canvas center: {canvas_pos}")
    
    if canvas_pos and canvas_pos != 'no_canvas':
        pos6 = json.loads(canvas_pos)
        send("Input.dispatchMouseEvent", {
            "type": "mousePressed", "x": pos6['x'], "y": pos6['y'], "button": "left", "clickCount": 1
        })
        time.sleep(0.1)
        send("Input.dispatchMouseEvent", {
            "type": "mouseReleased", "x": pos6['x'], "y": pos6['y'], "button": "left", "clickCount": 1
        })
        time.sleep(1)
    
    # Step 8: Verify the setting has changed
    settings = eval_js("""
    Array.from(document.querySelectorAll('button')).filter(function(b){
        return b.offsetParent && (b.textContent.includes('低') || b.textContent.includes('GPT') || b.textContent.includes('中'));
    }).map(function(b){return b.textContent.trim()}).join(' | ')
    """)
    print(f"VERIFIED settings: {settings}")

ws.close()