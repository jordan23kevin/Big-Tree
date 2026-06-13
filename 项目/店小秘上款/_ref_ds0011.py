import json, urllib.request, time
from websocket import create_connection

resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
pages = json.loads(resp.read())

add_p = None
for p in pages:
    if "popTemu/add" in p.get("url",""):
        add_p = p; break

if not add_p:
    pl = [p for p in pages if "popTemu/pageList/online" in p.get("url","")][0]
    ws = create_connection(pl["webSocketDebuggerUrl"], timeout=10)
    mid = [0]
    def cmd(m, p=None):
        mid[0] += 1
        ws.send(json.dumps({"id": mid[0], "method": m, "params": p or {}}))
        return json.loads(ws.recv())
    def js(e):
        r = cmd("Runtime.evaluate", {"expression": e, "returnByValue": True})
        return r.get("result",{}).get("result",{}).get("value",None)
    js("""document.querySelectorAll("button").forEach(function(b){
        if((b.textContent||"").trim().indexOf("创建产品")>=0) b.click()
    })""")
    time.sleep(5)
    ws.close()
    resp2 = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
    pages = json.loads(resp2.read())
    add_p = [p for p in pages if "popTemu/add" in p.get("url","")][0]

print("Add page ready")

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

# 引用产品
print("1. 引用产品...")
bx = js("""(function(){
    var b=document.querySelectorAll(".btn-box button");
    for(var i=0;i<b.length;i++){
        if((b[i].textContent||"").trim().indexOf("引用")>=0){
            var r=b[i].getBoundingClientRect();
            return JSON.stringify({x:(r.x+r.width*0.3)|0, y:(r.y+r.height/2)|0});
        }
    }
})()""")
b = json.loads(bx); click(b["x"], b["y"]); time.sleep(2)

# 引用现有产品
print("2. 引用现有产品...")
dbx = js("""(function(){
    var items=document.querySelectorAll(".ant-dropdown-menu-item");
    for(var i=0;i<items.length;i++){
        if(items[i].offsetParent && (items[i].textContent||"").trim().indexOf("引用现有产品")>=0){
            var r=items[i].getBoundingClientRect();
            return JSON.stringify({x:(r.x+r.width/2)|0, y:(r.y+r.height/2)|0});
        }
    }
})()""")
db = json.loads(dbx); click(db["x"], db["y"]); time.sleep(3)

# 搜索 in01
print("3. Searching in01...")
inp = js("""(function(){
    var m=document.querySelector(".product-ref-modal");
    var inputs=m.querySelectorAll("input.ant-input");
    for(var i=0;i<inputs.length;i++){
        if(inputs[i].offsetParent!==null){
            var r=inputs[i].getBoundingClientRect();
            return JSON.stringify({x:(r.x+r.width/2)|0, y:(r.y+r.height/2)|0});
        }
    }
})()""")
ip = json.loads(inp); click(ip["x"], ip["y"])
time.sleep(0.5)
cmd("Input.insertText", {"text": "in01"}); time.sleep(1)

# 搜索
print("4. 搜索...")
sb = js("""(function(){
    var m=document.querySelector(".product-ref-modal");
    var btns=m.querySelectorAll("button");
    for(var i=0;i<btns.length;i++){
        if((btns[i].textContent||"").trim()==="搜索"){
            var r=btns[i].getBoundingClientRect();
            return JSON.stringify({x:(r.x+r.width/2)|0, y:(r.y+r.height/2)|0});
        }
    }
})()""")
sp = json.loads(sb); click(sp["x"], sp["y"]); time.sleep(5)

# 引用
print("5. 引用...")
ref = js("""(function(){
    var m=document.querySelector(".product-ref-modal");
    var links=m.querySelectorAll("a");
    for(var i=0;i<links.length;i++){
        var t=(links[i].textContent||"").trim();
        var h=links[i].getAttribute("href")||"";
        if(t==="引用" && h.indexOf("quoteEdit")>=0){
            var r=links[i].getBoundingClientRect();
            return JSON.stringify({x:(r.x+r.width/2)|0, y:(r.y+r.height/2)|0, href:h});
        }
    }
})()""")
if ref:
    rf = json.loads(ref)
    print(f"   -> {rf['href']}")
    click(rf["x"], rf["y"])
    time.sleep(4)

ws.close()

resp3 = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
pg3 = json.loads(resp3.read())
for i, p in enumerate(pg3):
    url = p.get("url","")
    if "quoteEdit" in url:
        print(f"\nquoteEdit: [{i}] {url[:70]}")
