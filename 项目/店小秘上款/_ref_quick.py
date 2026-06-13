import json, urllib.request, time
from websocket import create_connection

resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
pages = json.loads(resp.read())
add_p = [p for p in pages if "popTemu/add" in p.get("url","")][0]
ws = create_connection(add_p["webSocketDebuggerUrl"], timeout=15)
mid = [0]

def cmd(m, p=None):
    mid[0] += 1
    ws.send(json.dumps({"id": mid[0], "method": m, "params": p or {}}))
    return json.loads(ws.recv())

def js(e):
    r = cmd("Runtime.evaluate", {"expression": e, "returnByValue": True})
    return r.get("result",{}).get("result",{}).get("value",None)

def click(x, y):
    cmd("Input.dispatchMouseEvent", {"type":"mousePressed","x":x,"y":y,"button":"left","clickCount":1})
    cmd("Input.dispatchMouseEvent", {"type":"mouseReleased","x":x,"y":y,"button":"left","clickCount":1})

time.sleep(2)

bx = json.loads(js("""()=>{var b=document.querySelectorAll('.btn-box button');for(var i=0;i<b.length;i++){if((b[i].textContent||'').trim().indexOf('引用')>=0){var r=b[i].getBoundingClientRect();return JSON.stringify({x:(r.x+r.width*0.3)|0,y:(r.y+r.height/2)|0})}}}"""))
click(bx["x"], bx["y"]); time.sleep(1.5)

dbx = json.loads(js("""()=>{var items=document.querySelectorAll('.ant-dropdown-menu-item');for(var i=0;i<items.length;i++){if(items[i].offsetParent&&(items[i].textContent||'').trim().indexOf('引用现有产品')>=0){var r=items[i].getBoundingClientRect();return JSON.stringify({x:(r.x+r.width/2)|0,y:(r.y+r.height/2)|0})}}}"""))
click(dbx["x"], dbx["y"]); time.sleep(2)

inp = json.loads(js("""()=>{var m=document.querySelector('.product-ref-modal');var inputs=m.querySelectorAll('input.ant-input');for(var i=0;i<inputs.length;i++){if(inputs[i].offsetParent!==null){var r=inputs[i].getBoundingClientRect();return JSON.stringify({x:(r.x+r.width/2)|0,y:(r.y+r.height/2)|0})}}}"""))
click(inp["x"], inp["y"]); time.sleep(0.3)
cmd("Input.insertText",{"text":"in01"}); time.sleep(1)

sb = json.loads(js("""()=>{var m=document.querySelector('.product-ref-modal');var btns=m.querySelectorAll('button');for(var i=0;i<btns.length;i++){if((btns[i].textContent||'').trim()==='搜索'){var r=btns[i].getBoundingClientRect();return JSON.stringify({x:(r.x+r.width/2)|0,y:(r.y+r.height/2)|0})}}}"""))
click(sb["x"], sb["y"]); time.sleep(3)

ref = js("""()=>{var m=document.querySelector('.product-ref-modal');var links=m.querySelectorAll('a');for(var i=0;i<links.length;i++){var t=(links[i].textContent||'').trim();var h=links[i].getAttribute('href')||'';if(t==='引用'&&h.indexOf('quoteEdit')>=0){var r=links[i].getBoundingClientRect();return JSON.stringify({x:(r.x+r.width/2)|0,y:(r.y+r.height/2)|0,href:h})}}}""")
if ref:
    rf = json.loads(ref)
    print(f"-> {rf['href']}")
    click(rf["x"], rf["y"])

ws.close()
time.sleep(3)
print("Done")
