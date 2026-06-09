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

send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1600, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.3)

# Step 1: Open settings panel
send("Runtime.evaluate", {"expression": """
(function(){
    var el = Array.from(document.querySelectorAll('*')).find(function(e){
        return e.offsetParent && e.textContent.trim().includes('1:1') && e.textContent.trim().includes('中');
    });
    if(el) { el.click(); return 'opened'; }
    return 'not_found';
})()
"""})
time.sleep(1.5)

# Check what model panel elements are now visible
panel = js("""
(function(){
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.textContent.trim().length > 0 && e.textContent.trim().length < 25 && e.children.length === 0;
    });
    var seen = {};
    var items = [];
    all.forEach(function(e){
        var t = e.textContent.trim();
        if(!seen[t]){ seen[t]=true; items.push(t); }
    });
    return items.join(' | ');
})()
""")
print(f"Panel items: {panel[:500]}")

# Click GPT Image 2
gpt_clicked = js("""
(function(){
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.children.length <= 1 && e.textContent.trim() === 'GPT Image 2';
    });
    // Try the last one (should be inside the panel)
    var target = all[all.length-1] || all[0];
    if(target) { target.click(); return 'clicked'; }
    return 'not_found';
})()
""")
print(f"GPT Image 2 clicked: {gpt_clicked}")
time.sleep(0.8)

# Click 低
low = js("""
(function(){
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.children.length <= 1 && e.textContent.trim() === '低';
    });
    var target = all.length > 1 ? all[all.length-1] : all[0];
    if(target) { target.click(); return 'clicked'; }
    return 'not_found';
})()
""")
print(f"低 clicked: {low}")
time.sleep(0.5)

# Click auto
auto = js("""
(function(){
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.children.length <= 1 && e.textContent.trim() === 'auto';
    });
    var target = all.length > 1 ? all[all.length-1] : all[0];
    if(target) { target.click(); return 'clicked'; }
    return 'not_found';
})()
""")
print(f"auto clicked: {auto}")
time.sleep(0.5)

# Click 1 img
one = js("""
(function(){
    var all = Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.children.length <= 1 && e.textContent.trim() === '1 img';
    });
    var target = all.length > 1 ? all[all.length-1] : all[0];
    if(target) { target.click(); return 'clicked'; }
    return 'not_found';
})()
""")
print(f"1 img clicked: {one}")
time.sleep(0.5)

# Close panel - click canvas
send("Input.dispatchMouseEvent", {"type":"mousePressed","x":300,"y":300,"button":"left","clickCount":1})
time.sleep(0.05)
send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":300,"y":300,"button":"left","clickCount":1})
time.sleep(1)

# Verify settings
verify = js("""
Array.from(document.querySelectorAll('button')).filter(function(b){
    return b.offsetParent && b.getBoundingClientRect().y > 1300;
}).map(function(b){
    return '(' + Math.round(b.getBoundingClientRect().x) + ',' + Math.round(b.getBoundingClientRect().y) + ') ' + b.textContent.trim().slice(0,40);
}).join(' | ')
""")
print(f"\nBottom buttons after config: {verify}")

# Also check credits
credits = js("""
Array.from(document.querySelectorAll('*')).filter(function(e){
    return e.offsetParent && e.getBoundingClientRect().y < 50 && e.textContent.trim().match(/^\\d+$/);
}).map(function(e){return e.textContent.trim()}).join(',')
""")
print(f"Top credits: {credits}")

ws.close()