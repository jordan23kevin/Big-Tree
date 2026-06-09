import json, time, websocket, sys, subprocess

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

# 1. Set viewport high enough
send("Emulation.setDeviceMetricsOverride", {"width": 1278, "height": 1450, "deviceScaleFactor": 1, "mobile": False})
time.sleep(0.5)

# 2. Find settings button  
btn_pos = js("""
(function(){
    var btn = Array.from(document.querySelectorAll('button')).find(function(b){
        return b.offsetParent && b.textContent.includes('· 1:1 ·');
    });
    if(!btn) return 'not_found';
    var r = btn.getBoundingClientRect();
    return JSON.stringify({x:Math.round(r.x+r.width/2), y:Math.round(r.y+r.height/2)});
})()
""")
print(f"Settings btn: {btn_pos}")

if btn_pos and btn_pos != 'not_found':
    p = json.loads(btn_pos)
    send("Input.dispatchMouseEvent", {"type":"mousePressed","x":p['x'],"y":p['y'],"button":"left","clickCount":1})
    time.sleep(0.05)
    send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p['x'],"y":p['y'],"button":"left","clickCount":1})
    time.sleep(1)

    # 3. Check panel visible texts
    texts = js("""
    Array.from(document.querySelectorAll('*')).filter(function(e){
        return e.offsetParent && e.children.length === 0 && e.textContent.trim().length < 30 && e.textContent.trim().length > 0;
    }).map(function(e){return e.textContent.trim()}).join(' | ')
    """)
    print(f"Panel texts: {texts[:400]}")

    # 4. Find all visible elements that say "GPT Image 2"
    gpt_els = js("""
    (function(){
        var all = Array.from(document.querySelectorAll('*')).filter(function(e){
            return e.offsetParent && e.textContent.trim() === 'GPT Image 2';
        });
        return JSON.stringify(all.map(function(e){
            var r = e.getBoundingClientRect();
            return {x:Math.round(r.x+r.width/2), y:Math.round(r.y+r.height/2), tag:e.tagName, children:e.children.length};
        }));
    })()
    """)
    print(f"GPT Image 2 elements: {gpt_els}")
    
    # 5. Click first visible GPT Image 2
    if gpt_els and gpt_els != '[]' and gpt_els != '':
        els = json.loads(gpt_els)
        if els and len(els) > 0:
            p2 = els[0]
            print(f"Clicking GPT Image 2 at ({p2['x']}, {p2['y']})")
            send("Input.dispatchMouseEvent", {"type":"mousePressed","x":p2['x'],"y":p2['y'],"button":"left","clickCount":1})
            time.sleep(0.05)
            send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p2['x'],"y":p2['y'],"button":"left","clickCount":1})
            time.sleep(1)
    
    # 6. Find "低" 
    low_els = js("""
    (function(){
        var all = Array.from(document.querySelectorAll('*')).filter(function(e){
            return e.offsetParent && e.textContent.trim() === '低';
        });
        return JSON.stringify(all.map(function(e){
            var r = e.getBoundingClientRect();
            return {x:Math.round(r.x+r.width/2), y:Math.round(r.y+r.height/2), tag:e.tagName};
        }));
    })()
    """)
    print(f"低 elements: {low_els}")
    
    if low_els and low_els != '[]' and low_els != '':
        els = json.loads(low_els)
        if els and len(els) > 0:
            p3 = els[0]
            print(f"Clicking 低 at ({p3['x']}, {p3['y']})")
            send("Input.dispatchMouseEvent", {"type":"mousePressed","x":p3['x'],"y":p3['y'],"button":"left","clickCount":1})
            time.sleep(0.05)
            send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p3['x'],"y":p3['y'],"button":"left","clickCount":1})
            time.sleep(0.5)

    # 7. Find "auto"
    auto_els = js("""
    (function(){
        var all = Array.from(document.querySelectorAll('*')).filter(function(e){
            return e.offsetParent && e.textContent.trim() === 'auto';
        });
        return JSON.stringify(all.map(function(e){
            var r = e.getBoundingClientRect();
            return {x:Math.round(r.x+r.width/2), y:Math.round(r.y+r.height/2)};
        }));
    })()
    """)
    print(f"auto elements: {auto_els}")
    
    if auto_els and auto_els != '[]' and auto_els != '':
        els = json.loads(auto_els)
        if els and len(els) > 0:
            p4 = els[0]
            print(f"Clicking auto at ({p4['x']}, {p4['y']})")
            send("Input.dispatchMouseEvent", {"type":"mousePressed","x":p4['x'],"y":p4['y'],"button":"left","clickCount":1})
            time.sleep(0.05)
            send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p4['x'],"y":p4['y'],"button":"left","clickCount":1})
            time.sleep(0.5)

    # 8. Find "1 img"
    oneimg_els = js("""
    (function(){
        var all = Array.from(document.querySelectorAll('*')).filter(function(e){
            return e.offsetParent && e.textContent.trim() === '1 img';
        });
        return JSON.stringify(all.map(function(e){
            var r = e.getBoundingClientRect();
            return {x:Math.round(r.x+r.width/2), y:Math.round(r.y+r.height/2)};
        }));
    })()
    """)
    print(f"1 img elements: {oneimg_els}")
    
    if oneimg_els and oneimg_els != '[]' and oneimg_els != '':
        els = json.loads(oneimg_els)
        if els and len(els) > 0:
            p5 = els[0]
            print(f"Clicking 1 img at ({p5['x']}, {p5['y']})")
            send("Input.dispatchMouseEvent", {"type":"mousePressed","x":p5['x'],"y":p5['y'],"button":"left","clickCount":1})
            time.sleep(0.05)
            send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":p5['x'],"y":p5['y'],"button":"left","clickCount":1})
            time.sleep(0.5)

    # 9. Close panel - click canvas
    send("Input.dispatchMouseEvent", {"type":"mousePressed","x":300,"y":400,"button":"left","clickCount":1})
    time.sleep(0.05)
    send("Input.dispatchMouseEvent", {"type":"mouseReleased","x":300,"y":400,"button":"left","clickCount":1})
    time.sleep(1)

    # 10. Verify
    after = js("""
    Array.from(document.querySelectorAll('button')).filter(function(b){
        return b.offsetParent;
    }).map(function(b){return b.textContent.trim()}).filter(function(t){return t.includes('img') || t.includes('GPT') || t.includes('中') || t.includes('低')}).join(' | ')
    """)
    print(f"After config: {after}")
else:
    print("Could not find settings button")

ws.close()