import json, urllib.request, time
from websocket import create_connection

resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
pages = json.loads(resp.read())
target = [p for p in pages if "popTemu/pageList" in p.get("url","")][0]
ws = create_connection(target["webSocketDebuggerUrl"], timeout=10)
mid = [0]

def cmd(m, p=None):
    mid[0] += 1
    ws.send(json.dumps({"id": mid[0], "method": m, "params": p or {}}))
    return json.loads(ws.recv())

def js(e):
    r = cmd("Runtime.evaluate", {"expression": e, "returnByValue": True})
    return r.get("result",{}).get("result",{}).get("value",None)

# Try various URLs for Temu product management
urls = [
    "https://www.dianxiaomi.com/web/popTemu/pageList/unpublish",
    "https://www.dianxiaomi.com/web/popTemu/pageList/pending",
    "https://www.dianxiaomi.com/web/popTemu/pageList/draft",
    "https://www.dianxiaomi.com/web/popTemu/pageList/online",
]

# Try the first one
print("Trying unpublish URL...")
js("window.location.href='https://www.dianxiaomi.com/web/popTemu/pageList/unpublish'")
time.sleep(4)

url = js("window.location.href")
title = js("document.title")
print(f"  URL: {url[:80]}")
print(f"  Title: {title}")

# Check for tabs
tabs = js("""(function(){
    var nav = document.querySelector(".ant-tabs-nav");
    if(!nav) return "no_tabs";
    var items = nav.querySelectorAll("[role=tab]");
    var res = [];
    for(var i=0;i<items.length;i++){
        res.push((items[i].textContent||"").trim().slice(0,20));
    }
    return JSON.stringify(res);
})()""")
print(f"  Tabs: {tabs}")

# Check for edit buttons
edits = js("""(function(){
    var all = document.querySelectorAll("button, a, span");
    var res = [];
    for(var i=0;i<all.length;i++){
        var t = (all[i].textContent||"").trim();
        if(t === "\u7f16\u8f91" && all[i].offsetParent && all[i].getBoundingClientRect().width > 20){
            res.push("found");
        }
    }
    return JSON.stringify(res);
})()""")
print(f"  Edit buttons: {edits}")

ws.close()
