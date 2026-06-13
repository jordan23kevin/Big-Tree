"""browser_ops.py - V3 浏览器操作封装(含自愈能力 + DS SKU操作)

支持:
- execute_safe_click() 多策略安全点击
- DS SKU 页面操作群(open/click/input/observe)
- auto_repair_selector() 自动修复
- fallback_locator_chain() 回退链
"""

import json, os, time, urllib.request, sys
from websocket import create_connection
from datetime import datetime

CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "config.json")
BASE_DIR = os.path.dirname(os.path.dirname(__file__))

sys.path.insert(0, BASE_DIR)
from core.recovery import (
    scan_page_dom, auto_repair_selector, build_fallback_chain,
    detect_ui_changes, apply_repair, load_page_index
)


# ===================== CDP 连接管理 =====================

def _cdp(target_url_filter=None):
    resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
    pages = json.loads(resp.read())
    target = None
    for p in pages:
        url = p.get("url","")
        if target_url_filter:
            if target_url_filter in url:
                target = p; break
        elif "popTemu" in url and "index.htm" not in url:
            target = p; break
    if not target:
        target = pages[0]
    ws_url = target.get("webSocketDebuggerUrl","")
    page_url = target.get("url","")
    ws = create_connection(ws_url, timeout=10)
    mid = [0]
    def cmd(method, params=None):
        mid[0] += 1
        ws.send(json.dumps({"id": mid[0], "method": method, "params": params or {}}))
        return json.loads(ws.recv())
    def js(expr):
        r = cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        return r.get("result",{}).get("result",{}).get("value",None)
    def close():
        try: ws.close()
        except: pass
    return ws, js, cmd, close, page_url


def _date_parts():
    now = datetime.now()
    return str(now.year), str(now.month) + "月", str(now.day).zfill(2)


# ===================== 安全点击(V3核心) =====================

def execute_safe_click(target_text=None, selector=None, label=None, page_name=None):
    ws, js, cmd, close, _ = _cdp()
    try:
        if target_text:
            r = js("""(function(){
                var all = document.querySelectorAll("a, button, span, [role=button], [role=link]");
                for(var i=0;i<all.length;i++){
                    var t = (all[i].textContent||"").trim();
                    if(t.indexOf('""" + target_text + """') >= 0){
                        if(all[i].offsetParent !== null){ all[i].click(); return "ok"; }
                    }
                }
                return "not_found";
            })()""")
            if r and r != "not_found":
                time.sleep(1)
                return {"success": True, "method": "text", "selector": target_text}

        if selector:
            exists = js("document.querySelector('" + selector + "') !== null")
            if exists:
                js("document.querySelector('" + selector + "')?.click()")
                time.sleep(1)
                return {"success": True, "method": "css", "selector": selector}

        return {"success": False, "method": "all_failed", "selector": selector or target_text or ""}
    except Exception as e:
        return {"success": False, "method": "exception", "selector": str(e)}
    finally:
        close()


# ===================== DS SKU 页面操作群 =====================

def open_product_list():
    """导航到产品管理页面."""
    ws, js, cmd, close, _ = _cdp()
    try:
        url = "https://www.dianxiaomi.com/web/popTemu/pageList/online"
        js("window.location.href='" + url + "'")
        time.sleep(3)
        return True
    finally:
        close()


def create_product():
    """点击创建产品,返回是否成功."""
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            var btns = document.querySelectorAll("button");
            for(var i=0;i<btns.length;i++){
                if((btns[i].textContent||"").trim().indexOf("创建产品")>=0){
                    btns[i].click(); return "ok";
                }
            }
            return "not_found";
        })()""")
        time.sleep(5)
        return r == "ok"
    finally:
        close()


def open_reference_dropdown():
    """点击引用产品按钮,打开下拉菜单."""
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            var btns = document.querySelectorAll(".btn-box button");
            for(var i=0;i<btns.length;i++){
                if((btns[i].textContent||"").trim().indexOf("引用")>=0){
                    btns[i].click(); return "ok";
                }
            }
            return "not_found";
        })()""")
        time.sleep(2)
        return r == "ok"
    finally:
        close()


def click_reference_existing():
    """在下拉菜单中点击引用现有产品."""
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            var items = document.querySelectorAll(".ant-dropdown-menu-item");
            for(var i=0;i<items.length;i++){
                if(items[i].offsetParent && (items[i].textContent||"").trim().indexOf("引用现有产品")>=0){
                    items[i].click(); return "ok";
                }
            }
            return "not_found";
        })()""")
        time.sleep(3)
        return r == "ok"
    finally:
        close()


def cdp_click(js, cmd, x, y):
    """CDP 鼠标点击指定坐标."""
    cmd("Input.dispatchMouseEvent", {"type": "mousePressed", "x": x, "y": y, "button": "left", "clickCount": 1})
    cmd("Input.dispatchMouseEvent", {"type": "mouseReleased", "x": x, "y": y, "button": "left", "clickCount": 1})


def search_reference_sku(sku: str) -> bool:
    """在引用弹窗中搜索 SKU 编号.

    流程:
    1. 查找搜索内容输入框(input.ant-input)
    2. 聚焦并输入 SKU 编号
    3. 点击搜索按钮
    4. 等待结果

    Returns: 是否成功触发搜索
    """
    ws, js, cmd, close, _ = _cdp()
    try:
        modal = js("document.querySelector('.product-ref-modal') !== null")
        if not modal:
            return False

        # 定位搜索输入框
        inp = js("""(function(){
            var m = document.querySelector(".product-ref-modal");
            if(!m) return null;
            var inputs = m.querySelectorAll("input.ant-input");
            for(var i=0;i<inputs.length;i++){
                if(inputs[i].offsetParent !== null){
                    var r = inputs[i].getBoundingClientRect();
                    return {x:r.x+r.width/2, y:r.y+r.height/2};
                }
            }
            return null;
        })()""")
        if not inp:
            return False
        if isinstance(inp, str):
            try: inp = json.loads(inp)
            except: return False

        # 点击聚焦
        cdp_click(js, cmd, inp["x"], inp["y"])
        time.sleep(0.5)

        # 输入 SKU
        cmd("Input.insertText", {"text": sku})
        time.sleep(1)

        # 点击搜索按钮
        sb = js("""(function(){
            var m = document.querySelector(".product-ref-modal");
            if(!m) return null;
            var btns = m.querySelectorAll("button");
            for(var i=0;i<btns.length;i++){
                if((btns[i].textContent||"").trim() === "\u641c\u7d22"){
                    var r = btns[i].getBoundingClientRect();
                    return {x:r.x+r.width/2, y:r.y+r.height/2};
                }
            }
            return null;
        })()""")
        if not sb:
            return False
        if isinstance(sb, str):
            try: sb = json.loads(sb)
            except: return False

        cdp_click(js, cmd, sb["x"], sb["y"])
        time.sleep(5)
        return True
    finally:
        close()


def click_first_reference() -> bool:
    """点击搜索结果中的第一个引用链接."""
    ws, js, cmd, close, _ = _cdp()
    try:
        ref = js("""(function(){
            var m = document.querySelector(".product-ref-modal");
            if(!m) return null;
            var links = m.querySelectorAll("a");
            for(var i=0;i<links.length;i++){
                var t = (links[i].textContent||"").trim();
                var h = links[i].getAttribute("href") || "";
                if(t === "\u5f15\u7528" && h.indexOf("quoteEdit") >= 0){
                    var r = links[i].getBoundingClientRect();
                    return {x:r.x+r.width/2, y:r.y+r.height/2, href:h};
                }
            }
            return null;
        })()""")
        if not ref:
            return False
        if isinstance(ref, str):
            try: ref = json.loads(ref)
            except: return False

        cdp_click(js, cmd, ref["x"], ref["y"])
        time.sleep(3)
        return True
    finally:
        close()


def fill_title_field(title: str) -> bool:
    """填写标题到 Temu 编辑页的标题输入框."""
    ws, js, cmd, close, _ = _cdp()
    try:
        inp = js("""(function(){
            var inputs = document.querySelectorAll("input[placeholder*='标题'], input[class*=title]");
            for(var i=0;i<inputs.length;i++){
                if(inputs[i].offsetParent !== null){
                    var r = inputs[i].getBoundingClientRect();
                    return {x:r.x+r.width/2, y:r.y+r.height/2};
                }
            }
            return null;
        })()""")
        if not inp:
            return False
        if isinstance(inp, str):
            try: inp = json.loads(inp)
            except: return False

        cdp_click(js, cmd, inp["x"], inp["y"])
        time.sleep(0.5)
        cmd("Input.insertText", {"text": title})
        time.sleep(1)
        return True
    finally:
        close()


def observe_page_state() -> dict:
    """观察当前页面状态,返回结构化描述.

    Returns:
        {"title": str, "url": str, "buttons": [str], "inputs": [str]}
    """
    ws, js, cmd, close, _ = _cdp()
    try:
        title = js("document.title") or ""
        url = js("window.location.href") or ""
        btns = js("""(function(){
            var b = document.querySelectorAll("button");
            var r = [];
            for(var i=0;i<b.length;i++){
                var t = (b[i].textContent||"").trim();
                if(t && b[i].offsetParent !== null) r.push(t.slice(0,30));
            }
            return JSON.stringify(r.slice(0,15));
        })()""") or "[]"
        try: btns = json.loads(btns)
        except: btns = []
        return {"title": title, "url": url, "buttons": btns}
    finally:
        close()


def is_modal_open() -> bool:
    """检查引用弹窗是否打开."""
    ws, js, cmd, close, _ = _cdp()
    try:
        return js("document.querySelector('.product-ref-modal') !== null") == True
    finally:
        close()


def current_url() -> str:
    """获取当前页面URL."""
    ws, js, cmd, close, _ = _cdp()
    try:
        return js("window.location.href") or ""
    finally:
        close()


def current_title() -> str:
    """获取当前页面标题."""
    ws, js, cmd, close, _ = _cdp()
    try:
        return js("document.title") or ""
    finally:
        close()


# ===================== V3 UI 检测 =====================

def check_ui_health(page_name: str) -> dict:
    ws, js, cmd, close, _ = _cdp()
    try:
        changes = detect_ui_changes(js, page_name)
        result = {
            "healthy": not changes.get("changed", False),
            "changes_detected": changes.get("changed", False),
            "version": changes.get("version", "0.0"),
            "issues": []
        }
        if changes.get("removed"):
            result["issues"].append({"type": "removed", "items": changes["removed"]})
        if changes.get("selector_changed"):
            result["issues"].append({"type": "selector_changed", "items": changes["selector_changed"]})
        return result
    finally:
        close()


def auto_repair_ui(page_name: str) -> dict:
    ws, js, cmd, close, _ = _cdp()
    try:
        changes = detect_ui_changes(js, page_name)
        if changes.get("changed"):
            apply_repair(js, page_name, changes)
            return {"repaired": True, "changes": changes}
        return {"repaired": False, "changes": None}
    finally:
        close()


# ===================== 页面导航 =====================

def goto_page(url="https://www.dianxiaomi.com/web/popTemu/pageList/online"):
    ws, js, cmd, close, _ = _cdp()
    try:
        js("window.location.href='" + url + "'")
        time.sleep(3)
        return True
    finally:
        close()


def open_dianxiaomi(url="https://www.dianxiaomi.com/web/popTemu/pageList/online"):
    return goto_page(url)


# ===================== 分类树维护(已有) =====================

def expand_tree():
    ws, js, cmd, close, _ = _cdp()
    try:
        js('document.querySelector("#sidebarBox > ul:nth-child(3) > li.title > div > i")?.click()')
        time.sleep(0.5)
        js('document.querySelector(".ant-modal .categories-item.is-all .fold-icon")?.click()')
        time.sleep(0.5)
        return True
    finally:
        close()

def date_tree_exists():
    year, month, day = _date_parts()
    ws, js, cmd, close, _ = _cdp()
    try:
        def find(name, pid):
            return js("(function(){var i=document.querySelectorAll('.categories-box')[2].querySelectorAll('.categories-item');for(var j=0;j<i.length;j++){var p=i[j].parentElement?i[j].parentElement.closest('.categories-item'):null;var pid2=p?p.getAttribute('data-id'):'';var t=i[j].querySelector('.label-title');var dt=t?(t.textContent||'').trim():'';if(dt==='"+name+"'&&pid2=='"+pid+"')return i[j].getAttribute('data-id')}return null})()")
        yid = find(year, "1")
        if not yid: return False
        mid = find(month, yid)
        if not mid: return False
        did = find(day, mid)
        if not did: return False
        return True
    finally:
        close()

def close_dialog():
    ws, js, cmd, close, _ = _cdp()
    try:
        modal = js('document.querySelector(".ant-modal-root")')
        if not modal:
            return "no_modal"
        r = js('(function(){var f=document.querySelector(".ant-modal-footer");if(!f)return"no_footer";var b=f.querySelector("button.ant-btn-primary");if(b){b.click();return"ok"}return"no_ok"})()')
        time.sleep(1.0)
        state = js('(function(){var m=document.querySelector(".ant-modal");if(!m)return"gone";var cls=m.className;return cls.indexOf("ant-zoom-leave")>=0?"leaving":"open"})()')
        if state in ("leaving", "open"):
            js('(function(){var r=document.querySelector(".ant-modal-root");if(r&&r.parentElement)r.parentElement.removeChild(r);return"removed"})()')
            time.sleep(0.3)
            return "force_removed"
        return r+"_closed"
    finally:
        close()

def create_date_tree():
    year, month, day = _date_parts()
    ws, js, cmd, close, _ = _cdp()
    try:
        def find(name, pid):
            return js("(function(){var i=document.querySelectorAll('.categories-box')[2].querySelectorAll('.categories-item');for(var j=0;j<i.length;j++){var p=i[j].parentElement?i[j].parentElement.closest('.categories-item'):null;var pid2=p?p.getAttribute('data-id'):'';var t=i[j].querySelector('.label-title');var dt=t?(t.textContent||'').trim():'';if(dt==='"+name+"'&&pid2=='"+pid+"')return i[j].getAttribute('data-id')}return null})()")
        def create(pid, nm):
            js('document.querySelector(".categories-item[data-id=\\"'+pid+'\\"] .action_icon.add")?.click()')
            time.sleep(0.5)
            js('(function(){var i=document.querySelectorAll(".ant-modal input[type=text]");for(var j=0;j<i.length;j++){{if(i[j].offsetParent!==null){i[j].focus();i[j].select();return true}}return false})()')
            time.sleep(0.2)
            cmd("Input.insertText", {"text": nm})
            time.sleep(0.3)
            js('(function(){var m=document.querySelector(".ant-modal-footer");if(!m)return;var b=m.querySelector("button.ant-btn-primary");if(b)b.click()})()')
            time.sleep(0.5)
        yid = find(year, "1")
        if not yid:
            create("1", year); yid = find(year, "1")
        mval = find(month, yid) if yid else None
        if not mval:
            create(yid, month); mval = find(month, yid)
        dval = find(day, mval) if mval else None
        if not dval:
            create(mval, day); dval = find(day, mval)
    finally:
        close()

def ensure_date_category_tree():
    ws, js, cmd, close, _ = _cdp()
    try:
        tree = js('(function(){var i=document.querySelectorAll("#sidebarBox > ul:nth-child(3) .categories-item");var names=[];for(var j=0;j<i.length;j++){var t=i[j].querySelector(".label-title");if(t)names.push((t.textContent||"").trim())}return JSON.stringify(names)})()')
        if tree:
            year, month, day = _date_parts()
            if year in tree and month in tree and day in tree:
                return True
    finally:
        close()
    expand_tree()
    if date_tree_exists():
        close_dialog()
        return True
    create_date_tree()
    close_dialog()
    return True


# ===================== 兼容旧接口 =====================

def click_element(selector):
    ws, js, cmd, close, _ = _cdp()
    try:
        return js("document.querySelector('" + selector + "')?.click()")
    finally:
        close()

def page_snapshot():
    ws, js, cmd, close, _ = _cdp()
    try:
        return {"title": js("document.title"), "url": js("window.location.href")}
    finally:
        close()
# ===================== Temu 页面操作 =====================

def navigate_to_pending():
    """导航到 Temu 半托管产品 → 待发布 页面."""
    ws, js, cmd, close, _ = _cdp()
    try:
        url = "https://www.dianxiaomi.com/web/popTemu/pageList/online"
        js("window.location.href='" + url + "'")
        time.sleep(3)
        # Click 待发布 tab
        r = js("""(function(){
            var tabs = document.querySelectorAll("[role=tab], [class*=tab], div[id*=tab]");
            for(var i=0;i<tabs.length;i++){
                var t = (tabs[i].textContent||"").trim();
                if(t.indexOf("\u5f85\u53d1\u5e03") >= 0){
                    tabs[i].click(); return "clicked";
                }
            }
            return "not_found";
        })()""")
        time.sleep(2)
        return r == "clicked"
    finally:
        close()


def click_first_edit():
    """点击待发布列表中的第一个编辑按钮."""
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            // Find all 编辑 buttons
            var btns = document.querySelectorAll("button, a");
            for(var i=0;i<btns.length;i++){
                var t = (btns[i].textContent||"").trim();
                if(t === "\u7f16\u8f91" || t.indexOf("\u7f16\u8f91") >= 0){
                    var rect = btns[i].getBoundingClientRect();
                    if(rect.width > 20 && rect.height > 10){
                        btns[i].click();
                        return "clicked";
                    }
                }
            }
            return "not_found";
        })()""")
        time.sleep(3)
        return r == "clicked"
    finally:
        close()


def fill_product_field(field_label: str, value: str) -> bool:
    """填写商品编辑页的指定字段."""
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            var inputs = document.querySelectorAll("input, textarea");
            for(var i=0;i<inputs.length;i++){
                var inp = inputs[i];
                if(inp.offsetParent === null) continue;
                var ph = inp.placeholder || "";
                var prev = inp.previousElementSibling;
                var label = prev ? (prev.textContent||"").trim() : "";
                if(label.indexOf('"""+ field_label + """') >= 0 || ph.indexOf('"""+ field_label + """') >= 0){
                    inp.focus(); inp.select();
                    var setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value").set;
                    setter.call(inp, '"""+ value + """');
                    inp.dispatchEvent(new Event("input", {bubbles:true}));
                    inp.dispatchEvent(new Event("change", {bubbles:true}));
                    return "filled";
                }
            }
            return "not_found";
        })()""")
        time.sleep(0.5)
        return "filled" in str(r)
    finally:
        close()


def doubao_send_and_switch(sku: str, images: list) -> bool:
    """发送图片+提示词到豆包,然后立刻切换回 Temu(不等待结果).

    并行模型 Thread A 入口.
    """
    import base64
    ws, js, cmd, close, _ = _cdp()
    result = False
    try:
        # Focus textarea
        js("""(function(){
            var ta = document.querySelector("textarea");
            if(ta) ta.focus();
        })()""")
        time.sleep(0.3)
        
        # Upload ALL images
        for img_path in images:
            if not os.path.exists(img_path):
                continue
            with open(img_path, "rb") as f:
                b64 = base64.b64encode(f.read()).decode()
            ext = os.path.splitext(img_path)[1].lstrip(".")
            mime = {"png":"image/png","jpg":"image/jpeg","jpeg":"image/jpeg","webp":"image/webp"}.get(ext,"image/png")
            name = os.path.basename(img_path)
            data_url = f"data:{mime};base64,{b64}"
            
            code = f"""
(async function(){{
    var ta = document.querySelector("textarea");
    if(!ta) return;
    try {{
        var resp = await fetch('{data_url}');
        var blob = await resp.blob();
        var file = new File([blob], '{name}', {{type:'{mime}'}});
        var dt = new DataTransfer();
        dt.items.add(file);
        ta.dispatchEvent(new ClipboardEvent('paste', {{
            clipboardData: dt, bubbles: true, cancelable: true
        }}));
    }} catch(e) {{}}
}})()
"""
            js(code)
            time.sleep(2)
        
        # Read prompt
        p_path = "D:\\Semems\\0AI\\doubao-temu-title-prompt.md"
        with open(p_path, "r", encoding="utf-8") as f:
            prompt = f.read()
        prompt += f"\n\n⑤ 货号规则\n中文标题末尾加:货号:{sku}\n英文标题末尾加:SKU: {sku}\n"
        
        # Insert prompt
        for i in range(0, len(prompt), 200):
            cmd("Input.insertText", {"text": prompt[i:i+200]})
            time.sleep(0.05)
        
        # Send via Enter
        js("""(function(){
            var ta = document.querySelector("textarea");
            if(ta) ta.dispatchEvent(new KeyboardEvent("keydown", {
                key:"Enter", code:"Enter", keyCode:13, which:13, bubbles:true
            }));
        })()""")
        time.sleep(2)
        result = True
    finally:
        close()
    return result


def doubao_get_title(sku: str, timeout: int = 180) -> str:
    """从豆包页面提取已生成的标题(Thread A 结果读取).

    轮询直到找到标题或超时.
    """
    import re, sys as _sys
    _sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    
    # Connect to doubao page
    resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
    pages = json.loads(resp.read())
    target = None
    for p in pages:
        if "doubao" in p.get("url","").lower():
            target = p; break
    if not target:
        return ""
    
    ws = create_connection(target["webSocketDebuggerUrl"], timeout=10)
    mid = [0]
    def _js(e):
        mid[0] += 1
        ws.send(json.dumps({"id": mid[0], "method": "Runtime.evaluate", "params": {"expression": e, "returnByValue": True}}))
        return json.loads(ws.recv()).get("result",{}).get("result",{}).get("value",None)
    
    start = time.time()
    title = ""
    while time.time() - start < timeout:
        try:
            content = _js("""(function(){
                var all = document.querySelectorAll("[class*=message], [class*=chat-content], [class*=markdown]");
                var msgs = [];
                for(var i=0;i<all.length;i++){
                    var t = (all[i].textContent||"").trim();
                    if(t && t.length > 100) msgs.push(t);
                }
                return msgs.length > 0 ? msgs[msgs.length-1] : "";
            })()""")
            if content and len(content) > 200:
                m = re.search(r"中文标题[::]\s*(.*?)(?:\n\s*英文标题)", content, re.DOTALL)
                if m:
                    t = m.group(1).strip()
                    t = re.sub(r"\n\s*.*$", "", t).strip()
                    if len(t) > 50:
                        title = t
                        break
            time.sleep(3)
        except:
            time.sleep(3)
    
    ws.close()
    return title

# ===================== Temu 图片处理流程 =====================

def temu_scroll_force_load():
    """页面强制加载:滚动到底部再回顶部,触发懒加载."""
    ws, js, cmd, close, _ = _cdp()
    try:
        js("window.scrollTo(0, document.body.scrollHeight)")
        time.sleep(1)
        js("window.scrollTo(0, 0)")
        time.sleep(0.5)
        return True
    finally:
        close()


def temu_locate_image_module() -> dict:
    """定位商品图片模块,返回模块位置信息.

    Returns:
        {"found": bool, "x": int, "y": int, "images_count": int}
    """
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            // 通过 text 定位 "商品图片" 或 "商品图片(3-10张)"
            var all = document.querySelectorAll("*");
            var moduleEl = null;
            for(var i=0;i<all.length;i++){
                var t = (all[i].textContent||"").trim();
                if(t.indexOf("\u5546\u54c1\u56fe\u7247") >= 0){
                    moduleEl = all[i];
                    break;
                }
            }
            if(!moduleEl) return JSON.stringify({found:false, images_count:0});
            
            // 统计模块内已有图片
            var container = moduleEl.closest(".form-card-content") || moduleEl.parentElement;
            var imgs = container ? container.querySelectorAll("img") : [];
            
            var r = moduleEl.getBoundingClientRect();
            return JSON.stringify({
                found: true,
                x: (r.x + r.width/2) | 0,
                y: (r.y + r.height/2) | 0,
                images_count: imgs.length
            });
        })()""")
        if r:
            return json.loads(r)
        return {"found": False, "images_count": 0}
    finally:
        close()


def temu_delete_first_image() -> bool:
    """删除商品图片模块的第一张图片."""
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            // 找到图片列表中的第一个删除按钮
            var delBtns = document.querySelectorAll("[class*=delete], [class*=del], [class*=remove], .icon_delete, [aria-label*=delete]");
            for(var i=0;i<delBtns.length;i++){
                if(delBtns[i].offsetParent !== null && delBtns[i].closest("[class*=upload], [class*=image], [class*=img]")){
                    delBtns[i].click();
                    return "clicked";
                }
            }
            // Fallback: 找第一个图片上的 close/删除图标
            var all = document.querySelectorAll("i, span, a");
            for(var i=0;i<all.length;i++){
                var t = (all[i].textContent||"").trim();
                var cls = all[i].className || "";
                if((t.indexOf("\u5220\u9664")>=0 || cls.indexOf("delete")>=0 || cls.indexOf("del")>=0) && all[i].offsetParent){
                    all[i].click(); return "clicked_fallback";
                }
            }
            return "not_found";
        })()""")
        time.sleep(2)
        return r is not None and "clicked" in str(r)
    finally:
        close()


def temu_upload_images(sku_path: str) -> int:
    """上传 SKU 目录图片到商品图片模块.

    Args:
        sku_path: SKU 目录路径

    Returns:
        上传成功的图片数量
    """
    import os, base64 as _b64
    ws, js, cmd, close, _ = _cdp()
    try:
        # 收集图片
        valid_exts = {".png", ".jpg", ".jpeg", ".webp"}
        all_files = os.listdir(sku_path)
        images = sorted([os.path.join(sku_path, f) for f in all_files
                        if os.path.splitext(f)[1].lower() in valid_exts  and (lambda x: x.lower().endswith(".jpg") or x.lower().endswith(".jpeg"))(f)])
        if not images:
            return 0

        # 点击选择图片按钮
        clicked = js("""(function(){
            var btns = document.querySelectorAll("button, a, span");
            for(var i=0;i<btns.length;i++){
                var t = (btns[i].textContent||"").trim();
                if(t.indexOf("\u9009\u62e9\u56fe\u7247") >= 0 || t.indexOf("\u4e0a\u4f20\u56fe\u7247") >= 0){
                    btns[i].click(); return "clicked";
                }
            }
            return "not_found";
        })()""")
        if "not_found" in str(clicked):
            return 0
        time.sleep(2)

        # 查找文件输入框并上传
        obj = cmd("Runtime.evaluate", {"expression": "document.querySelector('input[type=file]')", "returnByValue": False})
        oid = obj.get("result",{}).get("objectId","")
        if oid:
            bn = cmd("DOM.requestNode", {"objectId": oid})
            bid = bn.get("result",{}).get("backendNodeId", 0)
            abs_paths = [os.path.abspath(p) for p in images]
            cmd("DOM.setFileInputFiles", {"files": abs_paths, "backendNodeId": bid})
            time.sleep(2)
            # 触发 change 事件
            js("""(function(){
                var inp = document.querySelector("input[type=file]");
                if(inp) inp.dispatchEvent(new Event("change", {bubbles:true}));
            })()""")
            time.sleep(3)
            return len(images)
        return 0
    finally:
        close()


def temu_sort_image_to_first() -> bool:
    """将最后一张图片拖动到第一位."""
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            // 获取图片列表容器
            var containers = document.querySelectorAll("[class*=upload-list], [class*=image-list], [class*=img-list]");
            if(containers.length === 0) return "no_container";
            
            var container = containers[0];
            var imgs = container.querySelectorAll("img, [class*=image-item], [class*=img-item]");
            if(imgs.length < 2) return "need_at_least_2";
            
            var first = imgs[0];
            var last = imgs[imgs.length - 1];
            
            // 使用 HTML5 drag-and-drop API
            function triggerDrag(el, x, y) {
                var evt = new MouseEvent("mousedown", {bubbles:true, cancelable:true, clientX:x, clientY:y});
                el.dispatchEvent(evt);
            }
            
            var r1 = first.getBoundingClientRect();
            var r2 = last.getBoundingClientRect();
            
            // 模拟拖拽:从最后一张位置拖到第一张位置
            last.dispatchEvent(new MouseEvent("mousedown", {bubbles:true, cancelable:true, clientX:r2.x+r2.width/2, clientY:r2.y+r2.height/2}));
            // 拖拽事件
            last.dispatchEvent(new DragEvent("dragstart", {bubbles:true, cancelable:true, dataTransfer: new DataTransfer()}));
            first.dispatchEvent(new DragEvent("dragenter", {bubbles:true, cancelable:true}));
            first.dispatchEvent(new DragEvent("drop", {bubbles:true, cancelable:true}));
            first.dispatchEvent(new DragEvent("dragend", {bubbles:true, cancelable:true}));
            
            return "dragged";
        })()""")
        time.sleep(2)
        return "dragged" in str(r) or "ok" in str(r)
    finally:
        close()


def temu_refresh_material_images() -> bool:
    """点击产品素材图刷新按钮."""
    ws, js, cmd, close, _ = _cdp()
    try:
        sel_el = "#productProductInfo > div.form-card-content > div > form > div:nth-child(9) > div > div.ant-col.ant-form-item-control.css-1oz1bg8 > div > div > div > div.material-img-module > div > div > div.operate-box > a"
        r = js("""(function(){
            // Try the specific selector first, then fallback to text
            var el = document.querySelector('""" + sel_el + """');
            if(el){ el.click(); return "clicked_specific"; }
            
            // Fallback: find by text "\u5237\u65b0" or "\u7d20\u6750\u56fe"
            var all = document.querySelectorAll("a, button, span");
            for(var i=0;i<all.length;i++){
                var t = (all[i].textContent||"").trim();
                if(t.indexOf("\u7d20\u6750\u56fe\u5237\u65b0") >= 0 || t.indexOf("\u5237\u65b0\u7d20\u6750") >= 0){
                    all[i].click(); return "clicked_text";
                }
            }
            return "not_found";
        })()""")
        time.sleep(3)
        return r is not None and "clicked" in str(r)
    finally:
        close()


def temu_process_images(sku_path: str) -> dict:
    """完整图片处理流程(原子操作).

    执行顺序:
    1. 强制加载
    2. 定位模块
    3. 删除第一张
    4. 上传全部图片
    5. 排序(最后一张拖到第一)
    6. 刷新素材图

    Args:
        sku_path: SKU 目录路径

    Returns:
        {"success": bool, "step": str, "images_uploaded": int}
    """
    result = {"success": False, "step": "", "images_uploaded": 0}

    # Step 1: 强制加载
    temu_scroll_force_load()
    result["step"] = "force_load"

    # Step 2: 定位模块
    mod = temu_locate_image_module()
    if not mod.get("found"):
        return {**result, "step": "module_not_found"}
    result["step"] = "module_found"

    # Step 3: 删除第一张
    if mod["images_count"] > 0:
        deleted = temu_delete_first_image()
        result["step"] = f"delete_first:{deleted}"
    else:
        result["step"] = "no_image_to_delete"

    # Step 4: 上传图片
    count = temu_upload_images(sku_path)
    result["images_uploaded"] = count
    if count == 0:
        return {**result, "step": "upload_failed"}
    result["step"] = f"uploaded_{count}"

    # Step 5: 排序
    sorted_ok = temu_sort_image_to_first()
    result["step"] = f"sort:{sorted_ok}"

    # Step 6: 刷新素材图
    refreshed = temu_refresh_material_images()
    result["step"] = f"refresh:{refreshed}"

    result["success"] = True
    return result

# ===================== Temu 图片上传(重构版) =====================

def temu_upload_images_v2(sku_path: str) -> int:
    """上传 SKU 目录图片到商品图片模块(V2).

    流程:
    1. 点击 选择图片 的下拉箭头 → 打开菜单
    2. 点击 本地图片
    3. 通过 CDP 上传文件
    4. 触发 change 事件

    Args:
        sku_path: SKU 目录路径

    Returns:
        上传成功的图片数量
    """
    import os
    ws, js, cmd, close, _ = _cdp()
    try:
        # 收集图片
        valid_exts = {".png", ".jpg", ".jpeg", ".webp"}
        all_files = os.listdir(sku_path)
        images = sorted([os.path.join(sku_path, f) for f in all_files
                        if os.path.splitext(f)[1].lower() in valid_exts  and (lambda x: x.lower().endswith(".jpg") or x.lower().endswith(".jpeg"))(f)])
        if not images:
            return 0

        # 1. 滚动到图片模块
        js("""(function(){
            var mod = document.querySelector(".img-module");
            if(mod) mod.scrollIntoView({block:"center"});
        })()""")
        time.sleep(1)

        # 2. 点击 选择图片 的下拉箭头
        clicked = js("""(function(){
            var mod = document.querySelector(".img-module");
            if(!mod) return "no_module";
            var btn = mod.querySelector("button");
            if(!btn) return "no_btn";
            // Click the icon_down area (right side)
            var spans = btn.querySelectorAll(".icon_down");
            if(spans.length > 0){
                spans[0].click(); return "icon_clicked";
            }
            btn.click(); return "btn_clicked";
        })()""")
        time.sleep(2)

        # 3. 点击"本地图片"
        clicked_local = js("""(function(){
            var kids = document.body.children;
            for(var i=kids.length-1;i>=0;i--){
                var t = (kids[i].textContent||"").trim();
                if(t.indexOf("\u672c\u5730\u56fe\u7247") >= 0 && kids[i].offsetParent !== null){
                    var items = kids[i].querySelectorAll("li, span, a, [role=menuitem]");
                    for(var j=0;j<items.length;j++){
                        var txt = (items[j].textContent||"").trim();
                        if(txt === "\u672c\u5730\u56fe\u7247" || txt.indexOf("\u672c\u5730\u56fe\u7247") >= 0){
                            items[j].click(); return "clicked";
                        }
                    }
                }
            }
            return "not_found";
        })()""")
        time.sleep(2)
        if "not_found" in str(clicked_local):
            return 0

        # 4. 上传文件
        obj = cmd("Runtime.evaluate", {"expression": "document.querySelector('input[type=file]')", "returnByValue": False})
        oid = obj.get("result",{}).get("objectId","")
        if oid:
            bn = cmd("DOM.requestNode", {"objectId": oid})
            bid = bn.get("result",{}).get("backendNodeId", 0)
            abs_paths = [os.path.abspath(p) for p in images]
            cmd("DOM.setFileInputFiles", {"files": abs_paths, "backendNodeId": bid})
            time.sleep(1)
            # Trigger change event
            js("""(function(){
                var inp = document.querySelector("input[type=file]");
                if(inp) inp.dispatchEvent(new Event("change", {bubbles:true}));
            })()""")
            time.sleep(3)
            return len(images)
        return 0
    finally:
        close()


def temu_delete_all_images() -> int:
    """删除商品图片模块中的所有图片."""
    ws, js, cmd, close, _ = _cdp()
    try:
        # Scroll to image module
        js("""(function(){
            var mod = document.querySelector(".img-module");
            if(mod) mod.scrollIntoView({block:"center"});
        })()""")
        time.sleep(1)

        count = 0
        max_attempts = 20
        for attempt in range(max_attempts):
            deleted = js("""(function(){
                var mod = document.querySelector(".img-module");
                if(!mod) return "no_module";
                var delBtns = mod.querySelectorAll("[class*=delete], [class*=del], .icon_delete, i.icon_close, [aria-label*=delete]");
                for(var i=0;i<delBtns.length;i++){
                    if(delBtns[i].offsetParent !== null){
                        delBtns[i].click(); return "deleted";
                    }
                }
                // Try close/remove icons
                var imgs = mod.querySelectorAll(".img-list [class*=item], .img-list > div");
                if(imgs.length === 0) return "no_images";
                var closeIcons = imgs[0].querySelectorAll("i, span");
                for(var i=0;i<closeIcons.length;i++){
                    var cls = closeIcons[i].className || "";
                    if(cls.indexOf("close")>=0 || cls.indexOf("del")>=0 || cls.indexOf("delete")>=0){
                        closeIcons[i].click(); return "deleted_icon";
                    }
                }
                return "no_del_btn";
            })()""")
            if "no_images" in str(deleted) or "no_module" in str(deleted):
                break
            if "deleted" in str(deleted):
                count += 1
                time.sleep(1)
            else:
                break
        return count
    finally:
        close()


def temu_process_images_v2(sku_path: str) -> dict:
    """完整图片处理流程(V2).

    1. 强制加载
    2. 删除已有图片
    3. 上传全部新图片
    4. 将最后一张拖到第一位

    Args:
        sku_path: SKU 目录路径

    Returns:
        {"success": bool, "deleted": int, "uploaded": int, "sorted": bool}
    """
    result = {"success": False, "deleted": 0, "uploaded": 0, "sorted": False}

    # 1. 强制加载
    temu_scroll_force_load()
    time.sleep(0.5)

    # Close any open modal first
    ws, js, cmd, close, _ = _cdp()
    try:
        js("""(function(){
            var closeBtn = document.querySelector(".ant-modal-close");
            if(closeBtn) closeBtn.click();
        })()""")
    finally:
        close()
    time.sleep(1)

    # 2. 删除已有图片
    deleted = temu_delete_all_images()
    result["deleted"] = deleted

    # 3. 上传新图片
    uploaded = temu_upload_images_v2(sku_path)
    result["uploaded"] = uploaded
    if uploaded == 0:
        result["step"] = "upload_failed"
        return result

    # 4. 排序
    sorted_ok = temu_sort_image_to_first()
    result["sorted"] = sorted_ok

    # 5. 刷新素材图
    temu_refresh_material_images()

    result["success"] = True
    return result

# ===================== 颜色识别 + 勾选流程 =====================

def _rgb_to_color_name(r, g, b):
    """将 RGB 值映射到标准中文颜色名."""
    mx = max(r, g, b)
    mn = min(r, g, b)
    if mx < 30: return "黑色"
    if mx - mn < 15:
        if mx > 200: return "白色"
        if mx > 150: return "灰色"
        return "深灰色"
    if r > 180 and g < 100 and b < 100: return "红色"
    if r > 180 and g < 130 and b > 100:
        return "紫色" if b > 150 else "酒红色"
    if r > 200 and g > 150 and b < 100: return "橙色"
    if r > 200 and g > 200 and b < 120: return "黄色"
    if r > 180 and g > 140 and b > 140: return "粉色"
    if r < 100 and g > 140 and b < 100: return "绿色"
    if r < 100 and g < 150 and b > 180: return "蓝色"
    if r < 80 and g < 100 and b > 150: return "深蓝色"
    if r < 100 and g < 80 and b > 120: return "藏青色"
    if r > 200 and g > 180 and b > 180: return "米白色"
    if r > 180 and g > 180 and b > 200: return "浅蓝色"
    if r > 200 and g > 170 and b > 130: return "米色"
    if r > 180 and g > 130 and b > 100: return "卡其色"
    return None


def detect_color_from_image(img_path: str) -> str:
    """从 T恤图片检测颜色.

    Args:
        img_path: 图片路径

    Returns:
        颜色名称(如 "白色", "黑色"),识别失败返回 None
    """
    try:
        from PIL import Image
        img = Image.open(img_path).convert("RGB")
        w, h = img.size

        # 找到非黑色内容区域
        xs, ys = [], []
        for y in range(0, h, 100):
            for x in range(0, w, 100):
                p = img.getpixel((x, y))
                if max(p) > 50:
                    xs.append(x); ys.append(y)

        if len(xs) < 5:
            return "黑色"  # 几乎没有非黑像素 = 黑色T恤

        # 从内容中心采样
        cx = (min(xs) + max(xs)) // 2
        cy = (min(ys) + max(ys)) // 2
        samples = []
        for dx in range(-50, 51, 10):
            for dy in range(-50, 51, 10):
                px, py = cx + dx, cy + dy
                if 0 <= px < w and 0 <= py < h:
                    samples.append(img.getpixel((px, py)))

        r_avg = sum(p[0] for p in samples) // len(samples)
        g_avg = sum(p[1] for p in samples) // len(samples)
        b_avg = sum(p[2] for p in samples) // len(samples)
        return _rgb_to_color_name(r_avg, g_avg, b_avg)
    except Exception:
        return None


def temu_detect_and_check_colors(sku_dir: str) -> dict:
    """自动识别 T恤颜色并勾选页面颜色选项.

    流程:
    1. 强制加载页面
    2. 从图片检测颜色
    3. 定位颜色选择区域(text="颜色")
    4. 勾选匹配的颜色,取消勾选不匹配的
    5. 确认状态

    Args:
        sku_dir: SKU 目录路径

    Returns:
        {"success": bool, "detected_color": str, "checked": int, "unchecked": int}
    """
    import os
    result = {"success": False, "detected_color": "", "checked": 0, "unchecked": 0}

    # 1. 强制加载
    temu_scroll_force_load()
    time.sleep(0.5)

    # 2. 找到 T恤图片并检测颜色
    valid_exts = {".png", ".jpg", ".jpeg", ".webp"}
    tshirt_img = None
    for f in sorted(os.listdir(sku_dir)):
        if os.path.splitext(f)[1].lower() in valid_exts  and (lambda x: x.lower().endswith(".jpg") or x.lower().endswith(".jpeg"))(f):
            tshirt_img = os.path.join(sku_dir, f)
            break

    if not tshirt_img:
        return {**result, "detected_color": "no_image"}

    detected = detect_color_from_image(tshirt_img)
    if not detected:
        return {**result, "detected_color": "unknown"}

    result["detected_color"] = detected

    # 3. 定位颜色区域并勾选
    ws, js, cmd, close, _ = _cdp()
    try:
        # 通过 text="颜色" 定位颜色区域
        color_area = js("""(function(){
            var all = document.querySelectorAll("*");
            for(var i=0;i<all.length;i++){
                var t = (all[i].textContent||"").trim();
                if(t.indexOf("颜色") >= 0 || t.indexOf("色系") >= 0){
                    var parent = all[i].closest("[class*=form-card], [class*=section]");
                    if(parent) return "found_section";
                    return "found_text";
                }
            }
            return "not_found";
        })()""")

        if "not_found" in str(color_area):
            return {**result, "step": "color_section_not_found"}

        # 获取所有颜色选项(checkbox/标签)
        colors_checked = js("""(function(){
            var items = document.querySelectorAll("[class*=color], [class*=ant-checkbox], label");
            var target = '""" + detected + """';
            var matched = 0, unmatched = 0;
            for(var i=0;i<items.length;i++){
                var t = (items[i].textContent||"").trim();
                if(!t || t.length > 6) continue;
                var cb = items[i].querySelector("input[type=checkbox]");
                if(!cb) continue;
                var isChecked = cb.checked;
                if(t === target){
                    if(!isChecked){ cb.click(); matched++; }
                    else { matched++; }
                } else {
                    if(isChecked){ cb.click(); unmatched++; }
                }
            }
            return JSON.stringify({matched:matched, unmatched:unmatched});
        })()""")

        if colors_checked:
            import json as _j
            try:
                cr = _j.loads(colors_checked)
                result["checked"] = cr.get("matched", 0)
                result["unchecked"] = cr.get("unmatched", 0)
            except:
                pass

        result["success"] = True
    finally:
        close()

    return result


def detect_color_from_filenames(sku_dir):
    """从 SKU 目录文件名中提取颜色关键词."""
    import os
    color_kw = {
        "白正": "白色", "白": "白色",
        "黑": "黑色", "红": "红色", "蓝": "蓝色",
        "绿": "绿色", "黄": "黄色", "粉": "粉色",
        "紫": "紫色", "灰": "灰色", "橙": "橙色",
        "棕": "棕色", "米": "米色", "卡其": "卡其色",
        "杏": "杏色", "藏青": "藏青色", "驼": "驼色",
        "军绿": "军绿色", "玫红": "玫红色", "酒红": "酒红色",
    }
    try:
        for f in os.listdir(sku_dir):
            name = f.lower().replace("_","").replace("-","").replace(" ","")
            name = os.path.splitext(name)[0]
            for kw, color in sorted(color_kw.items(), key=lambda x: -len(x[0])):
                if kw in name:
                    return color
    except:
        pass
    return None


def temu_check_colors(sku_dir, detected_color):
    """在页面颜色区域勾选指定颜色,取消所有其他勾选.

    只在颜色/变种区域内操作 checkbox,不影响页面其他元素.
    """
    ws, js, cmd, close, _ = _cdp()
    try:
        r = js("""(function(){
            var cards = document.querySelectorAll("[class*=form-card]");
            var cs = null;
            for(var i=0;i<cards.length;i++){
                var t = (cards[i].textContent||"").trim();
                if(t.indexOf("\u989c\u8272") >= 0){
                    var labels = cards[i].querySelectorAll("label");
                    if(labels.length > 3){ cs = cards[i]; break; }
                }
            }
            if(!cs) return "no_color_section";
            var target = '""" + detected_color + """';
            var c = 0, u = 0;
            var items = cs.querySelectorAll("label, span");
            for(var i=0;i<items.length;i++){
                var t = (items[i].textContent||"").trim();
                if(!t || t.length > 6) continue;
                var cb = items[i].querySelector("input[type=checkbox]");
                if(!cb) continue;
                if(t === target && !cb.checked){ cb.click(); c++; }
                else if(t !== target && cb.checked){ cb.click(); u++; }
            }
            return JSON.stringify({checked:c, unchecked:u});
        })()""")
        time.sleep(1)
        return r
    finally:
        close()

# ===================== Playwright 图片上传集成 =====================

import asyncio

async def _playwright_upload_images(sku_path: str) -> dict:
    """使用 Playwright 上传 T恤图片到 Temu 编辑页.

    流程:
    1. 通过 Playwright 连接已打开的 Edge 浏览器
    2. 查找 选择图片 按钮并点击
    3. 选择 本地图片
    4. 上传文件(自动防重试)
    5. 拖拽到最后一张到第一张

    Returns:
        {"success": bool, "uploaded": int, "error": str}
    """
    import os, sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    from actions.product import get_tshirt_images

    result = {"success": False, "uploaded": 0, "error": ""}

    tshirt_list, _ = get_tshirt_images(sku_path)
    tshirt_images = tshirt_list
    if not tshirt_images:
        result["error"] = "no_tshirt_images"
        return result

    try:
        from playwright.async_api import async_playwright
    except ImportError:
        result["error"] = "playwright_not_installed"
        return result

    try:
        async with async_playwright() as p:
            # Connect to existing browser via CDP
            browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
            pages = browser.contexts[0].pages if browser.contexts else []

            # Find the right page (quoteEdit or add)
            target_page = None
            for page in pages:
                url = page.url
                if "quoteEdit" in url:
                    target_page = page
                    break
            if not target_page:
                for page in pages:
                    url = page.url
                    if "popTemu" in url:
                        target_page = page
                        break
            if not target_page:
                target_page = pages[0] if pages else await browser.new_page()

            await target_page.bring_to_front()

            # Step 1: Click 选择图片 button
            try:
                btn = target_page.get_by_role("button", name="选择图片").first
                await btn.click(timeout=5000)
                await asyncio.sleep(1.5)
            except Exception as e:
                result["error"] = f"click_select_image_failed: {e}"
                await browser.close()
                return result

            # Step 2: Click 本地图片 in menu
            try:
                menu = target_page.get_by_role("menu")
                local_btn = menu.get_by_text("本地图片")
                await local_btn.click(timeout=5000)
                await asyncio.sleep(1.5)
            except Exception as e:
                result["error"] = f"click_local_image_failed: {e}"
                await browser.close()
                return result

            # Step 3: Upload files via Playwright set_input_files
            try:
                file_input = target_page.locator("input[type=file]").first
                await file_input.set_input_files(tshirt_images)
                await asyncio.sleep(1.5)
                result["uploaded"] = len(tshirt_images)
                result["success"] = True
            except Exception as e:
                result["error"] = f"upload_failed: {e}"
                await browser.close()
                return result

            # Step 4: Drag last uploaded to first position
            try:
                await _playwright_drag_last_to_first(target_page)
            except Exception as e:
                result["warning"] = f"drag_failed: {e}"

            await browser.close()
    except Exception as e:
        result["error"] = f"playwright_error: {e}"

    return result


async def _playwright_drag_last_to_first(page) -> bool:
    """拖拽最后一张图片到第一位."""
    try:
        items = page.locator("[class*=img-list] > *, [class*=single-image], .image-item")
        count = await items.count()
        if count < 2:
            return False

        source = items.nth(count - 1)
        target = items.nth(0)

        box_src = await source.bounding_box()
        box_tgt = await target.bounding_box()
        if not box_src or not box_tgt:
            return False

        sx = box_src["x"] + box_src["width"] / 2
        sy = box_src["y"] + box_src["height"] / 2
        tx = box_tgt["x"] + box_tgt["width"] / 2
        ty = box_tgt["y"] + box_tgt["height"] / 2

        await page.mouse.move(sx, sy)
        await page.mouse.down()
        await page.mouse.move(tx, ty, steps=15)
        await page.mouse.up()
        await asyncio.sleep(1)
        return True
    except:
        return False


def playwright_upload_images(sku_path: str) -> dict:
    """同步入口:调用 Playwright 上传图片(异步转同步)."""
    try:
        result = asyncio.run(_playwright_upload_images(sku_path))
        return result
    except Exception as e:
        return {"success": False, "uploaded": 0, "error": str(e)}


def playwright_upload_sync(sku_path: str) -> dict:
    """直接可调用的同步版本."""
    import sys, os
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    from actions.product import get_tshirt_images

    tshirt_list, _ = get_tshirt_images(sku_path)
    tshirts = tshirt_list
    if not tshirts:
        return {"success": False, "uploaded": 0, "error": "no_tshirt"}

    # Try Playwright async route first
    result = playwright_upload_images(sku_path)
    if result.get("success"):
        return result

    # Fallback to CDP method
    return temu_upload_images_v2(sku_path)

# ===================== workflow 编排层接口(幂等函数) =====================

def send_doubao_async(sku: str, sku_dir: str):
    """发送图片+提示词到豆包,不等回复."""
    import asyncio
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_async_send_doubao(sku, sku_dir))
        loop.close()
    except:
        pass


async def _async_send_doubao(sku: str, sku_dir: str):
    """异步发豆包."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        doubao = None
        for pg in browser.contexts[0].pages:
            if "doubao" in pg.url.lower() and "chat" in pg.url:
                doubao = pg; break
        if not doubao: return
        
        await doubao.bring_to_front()
        imgs = [os.path.join(sku_dir, f) for f in os.listdir(sku_dir)
                if os.path.splitext(f)[1].lower() in {".png",".jpg",".jpeg",".webp"}]
        await doubao.locator("input[type=file]").first.set_input_files(imgs)
        import time as _t
        await asyncio.sleep(2)
        pt = open("D:\\Semems\\0AI\\doubao-temu-title-prompt.md", "r", encoding="utf-8").read()
        pt += f"\n\n结尾直接加:{sku}"
        ta = doubao.locator("textarea").first
        await ta.fill(pt); await ta.press("Enter")
        await browser.close()


def extract_title_from_doubao(sku: str) -> tuple:
    """从豆包提取标题,返回 (cn, en)."""
    import asyncio
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        cn, en = loop.run_until_complete(_async_extract_title(sku))
        loop.close()
        return cn or "", en or ""
    except:
        return "", ""


async def _async_extract_title(sku: str) -> tuple:
    """异步提取标题."""
    from playwright.async_api import async_playwright
    from openai import OpenAI
    cli = OpenAI(api_key="sk-fcb00237af104b55a7177f5c9b760780", base_url="https://api.deepseek.com")
    
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        doubao = None
        for pg in browser.contexts[0].pages:
            if "doubao" in pg.url.lower() and "chat" in pg.url:
                doubao = pg; break
        if not doubao: return "", ""
        
        reply = ""
        for _ in range(30):
            body = await doubao.evaluate("document.body.innerText")
            if body and sku in body and ("\u82f1\u6587\u6807\u9898" in body or "English" in body):
                reply = body; break
            await asyncio.sleep(2)
        if not reply:
            reply = await doubao.evaluate("document.body.innerText")
        
        text = reply[-8000:] if reply else ""
        r = cli.chat.completions.create(model="deepseek-chat",
            messages=[{"role":"user","content":f"\u4ece\u9875\u9762\u6587\u672c\u63d0\u53d6\u6700\u65b0\u4e00\u6761\u8d27\u53f7{sku}\u7684\u6807\u9898\u3002\u4e2d\u6587\u5b8c\u6574\u4fdd\u7559\u3002\u82f1\u6587<=200\u5b57\u7b26\u7eaf\u82f1\u6587\u672b\u5c3e\u542b{sku}\u3002JSON:{{'cn':'','en':''}}\n\n{text}"}],
            max_tokens=1000, temperature=0)
        raw = r.choices[0].message.content.strip().replace("```json","").replace("```","").strip()
        import json as _j
        data = _j.loads(raw)
        await browser.close()
        return data.get("cn",""), data.get("en","")


def reference_and_enter(sku: str):
    """引用 IN01 → 进入编辑页."""
    import asyncio
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_async_reference(sku))
        loop.close()
    except:
        pass


async def _async_reference(sku: str):
    """异步引用流程."""
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        pl = None
        for pg in browser.contexts[0].pages:
            if "pageList/online" in pg.url: pl = pg; break
        if not pl: return
        
        # Check if already in quoteEdit
        for pg in browser.contexts[0].pages:
            if "quoteEdit" in pg.url:
                await browser.close(); return
        
        await pl.bring_to_front()
        btn = pl.get_by_role("button", name="\u521b\u5efa\u4ea7\u54c1").first
        if await btn.count() > 0: await btn.click(); await asyncio.sleep(3)
        
        add_p = None
        for pg in browser.contexts[0].pages:
            if "popTemu/add" in pg.url: add_p = pg; break
        if not add_p: return
        
        await add_p.bring_to_front()
        ref = add_p.get_by_role("button", name="\u5f15\u7528\u4ea7\u54c1").first
        if await ref.count() > 0: await ref.click(); await asyncio.sleep(1.5)
        else: return
        
        try:
            item = add_p.locator(".ant-dropdown-menu-item").filter(has_text="\u5f15\u7528\u73b0\u6709\u4ea7\u54c1").first
            await item.wait_for(state="visible", timeout=5000); await item.click()
        except: return
        
        try: await add_p.locator(".product-ref-modal").first.wait_for(state="visible", timeout=5000)
        except: pass
        
        for x in range(await add_p.locator("input").count()):
            bx = await add_p.locator("input").nth(x).bounding_box()
            if bx and bx["x"] > 110 and bx["y"] > 200 and bx["y"] < 220:
                await add_p.locator("input").nth(x).fill("IN01")
                await add_p.locator("input").nth(x).press("Enter"); break
        await asyncio.sleep(1.5)
        
        await add_p.evaluate("""()=>{
            var m=document.querySelector(".product-ref-modal");
            if(!m)return;
            var r=m.querySelectorAll("table tr");
            for(var x of r){
                if(x.innerText.includes("IN01")){
                    var c=x.querySelectorAll("a,span,button");
                    for(var y of c){
                        if(y.innerText.trim()==="引用"&&y.offsetParent!==null){
                            y.click();
                            return;
                        }
                    }
                }
            }
        }""")
        await asyncio.sleep(1.5)
        await browser.close()


def fill_titles(sku: str, title_content: str):
    """填写中英文标题到编辑页."""
    import asyncio
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_async_fill_titles(sku, title_content))
        loop.close()
    except:
        pass


async def _async_fill_titles(sku: str, content: str):
    from playwright.async_api import async_playwright
    from openai import OpenAI
    cli = OpenAI(api_key="sk-fcb00237af104b55a7177f5c9b760780", base_url="https://api.deepseek.com")
    
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        target = None
        for pg in browser.contexts[0].pages:
            if "quoteEdit" in pg.url: target = pg; break
        if not target: return
        
        r = cli.chat.completions.create(model="deepseek-chat",
            messages=[{"role":"user","content":f"\u63d0\u53d6\u4e2d\u6587\u6807\u9898\u548c\u82f1\u6587\u6807\u9898\u3002\n\n{content}\n\nJSON:{{'cn':'','en':''}}"}],
            max_tokens=600, temperature=0)
        raw = r.choices[0].message.content.strip().replace("```json","").replace("```","").strip()
        import json as _j
        d = _j.loads(raw)
        cn, en = d.get("cn",""), d.get("en","")
        
        await target.bring_to_front(); await asyncio.sleep(0.5)
        if cn:
            ci = target.locator(".ant-form-item").filter(has=target.locator("label:has-text('\u4ea7\u54c1\u6807\u9898')")).locator("input[type=text],textarea").first
            await ci.click(); await ci.press("Control+a"); await ci.press("Delete"); await ci.fill(cn)
        if en:
            ei = target.locator(".ant-form-item").filter(has=target.locator("label:has-text('\u82f1\u6587\u6807\u9898')")).locator("input[type=text],textarea").first
            await ei.click(); await ei.press("Control+a"); await ei.press("Delete"); await ei.fill(en)
        await browser.close()


def set_color(sku: str):
    """勾选颜色(只操作颜色区域 checkbox)."""
    import asyncio
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_async_set_color())
        loop.close()
    except:
        pass


async def _async_set_color():
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        target = None
        for pg in browser.contexts[0].pages:
            if "quoteEdit" in pg.url: target = pg; break
        if not target: return
        
        await target.evaluate("()=>{var c=document.querySelectorAll('[class*=form-card]');for(var i=0;i<c.length;i++){var h=c[i].querySelector('[class*=header],[class*=title]');if(h&&(h.textContent||'').trim().indexOf('\\u53d8\\u79cd\\u5c5e\\u6027')>=0){var fi=c[i].querySelectorAll('[class*=ant-form-item]');for(var j=0;j<fi.length;j++){var lb=fi[j].querySelector('[class*=ant-form-item-label]');if(!lb)continue;var lt=(lb.textContent||'').trim();if(lt.indexOf('\\u989c\\u8272')<0)continue;var it=fi[j].querySelectorAll('label,span');for(var k=0;k<it.length;k++){var t=(it[k].textContent||'').trim();if(!t||t.length>6)continue;var cb=it[k].querySelector('input[type=checkbox]');if(!cb)continue;if(t==='\\u767d\\u8272'&&!cb.checked)cb.click();else if(t!=='\\u767d\\u8272'&&cb.checked)cb.click();}}}}}}")
        await browser.close()


def process_images(sku_dir: str):
    """图片处理:删除->上传->排序->刷新."""
    import asyncio
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(_async_process_images(sku_dir))
        loop.close()
    except:
        pass


async def _async_process_images(sku_dir: str):
    from playwright.async_api import async_playwright
    import sys as _sys, os as _os, json as _j
    _sys.path.insert(0, _os.path.dirname(_os.path.dirname(__file__)))
    from actions.product import get_tshirt_images
    
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        target = None
        for pg in browser.contexts[0].pages:
            if "quoteEdit" in pg.url: target = pg; break
        if not target: return
        
        tshirt_list, _ = get_tshirt_images(sku_dir)
        jpg = tshirt_list
        jpg_file = jpg[0] if jpg else None
        if not jpg_file: return
        
        btns = target.locator("button").filter(has_text="\u9009\u62e9\u56fe\u7247")
        rc = await btns.count()
        for ri in range(rc):
            await target.evaluate(f"""()=>{{var t=document.querySelectorAll("table");var tt=null;t.forEach(function(x){{if(x.innerText.includes("SKC")){{tt=x;}}}});if(!tt)return;var r=tt.querySelectorAll("tbody tr")[{ri}];if(!r)return;var d=r.querySelector(".icon_delete");if(d){{d.click();}}}}""")
            await asyncio.sleep(0.5)
            await target.evaluate("""()=>{var ok=document.querySelector(".ant-btn-primary");if(ok&&(ok.textContent||"").trim()==="确定")ok.click();}""")
            await asyncio.sleep(0.5)
            await btns.nth(ri).click(); await asyncio.sleep(1.5)
            async with target.expect_file_chooser(timeout=5000) as fc_info:
                try:
                    item = target.locator(".ant-dropdown-menu-item").filter(has_text="本地图片")
                    await item.wait_for(state="visible", timeout=5000); await item.click()
                except:
                    dd = target.locator(".ant-dropdown:visible")
                    if await dd.count() > 0: await dd.first.locator(".ant-dropdown-menu-item").first.click()
            fc = await fc_info.value; await fc.set_files(jpg_file)
            for _ in range(20):
                body = await target.evaluate("document.body.innerText")
                if "上传成功" in (body or ""): await asyncio.sleep(0.5); break
                await asyncio.sleep(0.5)
            d = await target.evaluate(f"""()=>{{var t=document.querySelectorAll("table");var tt=null;t.forEach(function(x){{if(x.innerText.includes("SKC")){{tt=x;}}}});if(!tt)return JSON.stringify({{e:1}});var r=tt.querySelectorAll("tbody tr")[{ri}];if(!r)return JSON.stringify({{e:1}});var im=r.querySelector(".image-box")?.children;if(!im||im.length<2)return JSON.stringify({{e:2}});var l=im[im.length-1].getBoundingClientRect();var f=im[0].getBoundingClientRect();return JSON.stringify({{fx:l.x+l.width/2,fy:l.y+l.height/2,tx:f.x+f.width/2,ty:f.y+f.height/2}});}}""")
            d2 = _j.loads(d) if isinstance(d, str) else {}
            if "e" not in d2:
                await target.mouse.move(d2["fx"], d2["fy"]); await asyncio.sleep(0.1)
                await target.mouse.down()
                for s in range(1, 11):
                    await target.mouse.move(d2["fx"]+(d2["tx"]-d2["fx"])*s/10, d2["fy"]+(d2["ty"]-d2["fy"])*s/10)
                    await asyncio.sleep(0.03)
                await target.mouse.up()
        ref_el = target.locator(".material-img-module .attach-icons[title='刷新']").first
        if await ref_el.is_visible(): await ref_el.click()
        await browser.close()


def select_category():
    """选择分类(占位,待实现)."""
    pass


def fill_skc_codes(sku: str):
    """SKC货号(占位,待实现)."""
    pass


def pre_publish_check():
    """发布前检查(占位,待实现)."""
    pass


def publish_product():
    """发布(占位,待实现)."""
    pass

# ===================== workflow 异步接口函数(do_*) =====================

import asyncio, os, sys as _sys, json as _j, time as _t
_sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))


def find_page(browser_ctx, url_keyword: str):
    """在浏览器上下文中查找包含关键词的页面."""
    for pg in browser_ctx.pages:
        if url_keyword in pg.url:
            return pg
    return None




async def do_doubao_send(doubao, sku: str, sku_dir: str):
    """发豆包:传图->填提示词->按回车(不等回复)."""
    import os
    # 1. 读图片
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    files = [os.path.join(sku_dir, f) for f in os.listdir(sku_dir)
             if os.path.splitext(f)[1].lower() in img_exts]
    
    # 2. 切换页面
    await doubao.bring_to_front()
    await asyncio.sleep(0.5)
    
    # 3. 先清空旧图片,再上传新图片(防止跨SKU累加)
    fi = doubao.locator("input[type=file]").first
    if await fi.count() > 0:
        try:
            await fi.set_input_files([])  # 清空
        except: pass
        await asyncio.sleep(0.3)
        await fi.set_input_files(files)
        # 等待百分比出现(进度条出现),再等它消失(上传完成)
        had_pct = False
        for sec in range(25):
            has_pct = await doubao.evaluate('''() => {
                var t = document.body.innerText || "";
                return /\d+\s*%/.test(t);
            }''')
            if has_pct:
                had_pct = True
            if had_pct and not has_pct:
                await asyncio.sleep(0.3)
                break
            # 前5秒从未出现百分比 → 可能已瞬间完成
            if sec >= 4 and not had_pct:
                break
            if sec == 24:
                print(f"  [doubao] Upload still in progress after 25s, continuing...")
            await asyncio.sleep(1)
    
    # 4. 读取提示词 + 追加货号
    pt_path = "D:\\Semems\\0AI\\doubao-temu-title-prompt.md"
    pt = open(pt_path, "r", encoding="utf-8").read()
    # 替换 <SKU> 占位符为当前货号
    pt = pt.replace("<SKU>", sku)
    # 5. 记录当前页面长度(用于后续只提取新回复)
    before_len = len(await doubao.evaluate("document.body.innerText") or "")
    # 6. 填入并发送
    ta = doubao.locator("textarea").first
    if await ta.count() > 0:
        await ta.fill(pt)
        await asyncio.sleep(0.3)
        await ta.press("Enter")
        # 存到页面 dataset 供提取时使用
        try:
            await doubao.evaluate(f"document.body.dataset.doubaoBeforeLen='{before_len}'")
        except: pass
        print(f"  [doubao] Sent for {sku}")



async def do_reference(browser_ctx, pl_page):
        """Reference IN01, return quoteEdit page."""
        if not pl_page: return None

        # Navigate to online page to reset state
        try:
            await pl_page.goto("https://www.dianxiaomi.com/web/popTemu/pageList/online", wait_until="networkidle", timeout=30000)
            await asyncio.sleep(1)
        except:
            return None

        # Click create product button
        btn = pl_page.get_by_role("button", name="创建产品").first
        if await btn.count() > 0:
            await btn.click()
            await asyncio.sleep(1.5)
        else:
            return None

        # Find add page
        add_p = find_page(browser_ctx, "popTemu/add")
        if not add_p: return None

        await add_p.bring_to_front()
        await asyncio.sleep(1)

        # Click reference button
        ref = add_p.get_by_role("button", name="引用产品").first
        if await ref.count() == 0: return None
        await ref.click()
        await asyncio.sleep(1.5)

        # Click existing product
        try:
            item = add_p.locator(".ant-dropdown-menu-item").filter(has_text="引用现有产品").first
            await item.wait_for(state="visible", timeout=5000)
            await item.click()
        except:
            return None

        # Wait for modal
        try:
            await add_p.locator(".product-ref-modal").first.wait_for(state="visible", timeout=5000)
        except: pass
        await asyncio.sleep(1)

        # Search IN01
        for x in range(await add_p.locator("input").count()):
            bx = await add_p.locator("input").nth(x).bounding_box()
            if bx and bx["x"] > 110 and bx["y"] > 200 and bx["y"] < 220:
                await add_p.locator("input").nth(x).fill("IN01")
                await add_p.locator("input").nth(x).press("Enter")
                break
        await asyncio.sleep(1.5)

        # Click reference
        await add_p.evaluate("""()=>{
            var m=document.querySelector(".product-ref-modal");
            if(!m)return;
            var r=m.querySelectorAll("table tr");
            for(var x of r){
                if(x.innerText.includes("IN01")){
                    var c=x.querySelectorAll("a,span,button");
                    for(var y of c){
                        if(y.innerText.trim()==="引用"&&y.offsetParent!==null){
                            y.click();
                            return;
                        }
                    }
                }
            }
        }""")
        await asyncio.sleep(1.5)

        # Find quoteEdit
        qe = find_page(browser_ctx, "quoteEdit")
        if qe: return qe
        if "quoteEdit" in add_p.url:
            return add_p
        return None
async def do_extract_title(doubao, sku):
    """从豆包页面提取标题 — 本地DOM解析替代DeepSeek API."""
    import re as _re
    await doubao.bring_to_front()

    # 轮询等回复(同原先逻辑)
    for _ in range(30):
        body = await doubao.evaluate("document.body.innerText")
        if body and body.count(sku) >= 4:
            break
        await asyncio.sleep(0.5)

    # 用DOM选择器找最后的AI回复(不含"[强制规则]"且含SKU的inner-item)
    text = await doubao.evaluate(f"""() => {{
        var items = document.querySelectorAll('div[class*="inner-item"]');
        for (var i = items.length - 1; i >= 0; i--) {{
            var t = items[i].innerText || '';
            if (t.includes('{sku}') && !t.startsWith('[强制规则]')) {{
                return t;
            }}
        }}
        return '';
    }}""")

    if not text:
        return "", ""

    # 解析CN和EN:找以SKU结尾且长度>30的行
    lines = text.split("\n")
    cn, en = "", ""
    title_lines = [
        l.strip() for l in lines
        if l.strip().endswith(sku) and len(l.strip()) > 30
    ]
    if len(title_lines) >= 2:
        cn, en = title_lines[0], title_lines[1]
    elif len(title_lines) == 1:
        if _re.search(r'[\u4e00-\u9fff]', title_lines[0]):
            cn = title_lines[0]
        else:
            en = title_lines[0]

    return cn, en

async def do_fill_titles(target, cn_title, en_title):
    """填写中英文标题."""
    await target.bring_to_front()
    await asyncio.sleep(0.5)
    
    if cn_title:
        ci = target.locator(".ant-form-item").filter(has=target.locator("label:has-text('\u4ea7\u54c1\u6807\u9898')")).locator("input[type=text],textarea").first
        await ci.click()
        await ci.press("Control+a")
        await ci.press("Delete")
        await ci.fill(cn_title)
        print(f"  CN filled ({len(cn_title)} chars used)")
    
    if en_title:
        ei = target.locator(".ant-form-item").filter(has=target.locator("label:has-text('\u82f1\u6587\u6807\u9898')")).locator("input[type=text],textarea").first
        await ei.click()
        await ei.press("Control+a")
        await ei.press("Delete")
        await ei.fill(en_title)
        print(f"  EN filled ({len(en_title)} chars used)")
async def do_set_color(target, sku_dir=None):
    """Auto-detect colors from filenames, check only matching color checkboxes.
    
    工业级稳定方案：
    1. 找变种属性卡片
    2. 在卡内按 label text="颜色" 精确定位颜色 form-item
    3. 只操作颜色区域的 checkbox，完全不碰尺码
    """
    import re
    detected_colors = set()
    if sku_dir:
        import os as _os
        for f in _os.listdir(sku_dir):
            name = f.lower()
            if "白" in name or "white" in name: detected_colors.add("白色")
            if "黑" in name or "black" in name: detected_colors.add("黑色")
            if "红" in name or "red" in name: detected_colors.add("红色")
            if "蓝" in name or "blue" in name: detected_colors.add("蓝色")
            if "绿" in name or "green" in name: detected_colors.add("绿色")
            if "黄" in name or "yellow" in name: detected_colors.add("黄色")
            if "灰" in name or "gray" in name or "grey" in name: detected_colors.add("灰色")
            if "粉" in name or "pink" in name: detected_colors.add("粉色")
            if "紫" in name or "purple" in name: detected_colors.add("紫色")
    if not detected_colors:
        detected_colors = {"白色"}
    target_colors = list(detected_colors)
    print(f"  Colors: {target_colors}")

    # 用 Playwright locator 精确定位颜色区域
    cards = target.locator("[class*=form-card]")
    card_count = await cards.count()
    for i in range(card_count):
        card = cards.nth(i)
        # 只找变种属性卡片
        h = card.locator("[class*=header],[class*=title]").first
        if await h.count() == 0: continue
        ht = (await h.text_content() or "").strip()
        if "变种属性" not in ht: continue

        try:
            # 在卡片内按 label 文本="颜色" 精确定位颜色 form-item
            color_label = card.locator("text=颜色").first
            if await color_label.count() == 0: continue
            # 向上到 form-item 父节点
            color_section = color_label.locator("xpath=ancestor::*[contains(@class,'ant-form-item')]").first
            if await color_section.count() == 0: continue

            # 只在这个颜色 form-item 内部找 checkbox，绝对不碰尺码
            cbs = color_section.locator("input[type=checkbox]")
            cb_count = await cbs.count()
            for j in range(cb_count):
                cb = cbs.nth(j)
                # 取附近文本：找checkbox的兄弟label/span里的文本
                txt = ""
                # 先找 checkbox 所在的 label 的文本
                label = cb.locator("xpath=ancestor::label").first
                if await label.count():
                    raw = (await label.text_content() or "").strip()
                    txt = re.sub(r'\s+', '', raw)
                if not txt or len(txt) > 6:
                    # 退一步找checkbox的兄弟span
                    sibling = cb.locator("xpath=following-sibling::*").first
                    if await sibling.count():
                        raw = (await sibling.text_content() or "").strip()
                        txt = re.sub(r'\s+', '', raw)
                if not txt or len(txt) > 6: continue

                should_check = txt in target_colors
                is_checked = await cb.is_checked()
                if should_check and not is_checked:
                    await cb.check()
                    print(f"    ✓ 勾选 {txt}")
                elif not should_check and is_checked:
                    await cb.uncheck()
                    print(f"    ✗ 取消 {txt}")
        except Exception as e:
            print(f"  color section error: {e}")
            continue
async def do_process_images(target, sku_dir: str, color_images: dict):
    """图片处理:按颜色匹配到对应行 → 删除→上传→排序→刷新.
    修复:(2026-06-08)严格计数,只删除第一张主体图;删除后验证数量;强制使用当前SKU图片.
    保证处理后总图片数保持不变(引用模板进来默认8张 → 处理完仍为8张)
    """
    import asyncio
    _j = __import__("json")

    # 1. 获取 SKC 表格每一行的颜色标签
    row_colors = await target.evaluate("""() => {
        var tables = document.querySelectorAll("table");
        var skcTable = null;
        tables.forEach(function(t){if(t.innerText.includes("SKC")){ skcTable = t; }});
        if(!skcTable) return "[]";
        var rows = skcTable.querySelectorAll("tbody tr");
        var colors = [];
        rows.forEach(function(r){
            var firstCell = r.querySelector("td");
            if(firstCell){
                var txt = (firstCell.textContent || "").trim();
                colors.push(txt);
            }
        });
        return JSON.stringify(colors);
    }""");
    row_colors = _j.loads(row_colors) if row_colors else []
    print(f"  SKC rows: {row_colors}")

    if not row_colors:
        return

    btns = target.locator("button").filter(has_text="选择图片")
    rc = await btns.count()

    for ri in range(min(rc, len(row_colors))):
        row_color = row_colors[ri] if ri < len(row_colors) else ""
        # 找匹配该颜色的图片
        img_files = []
        for c, files in color_images.items():
            if c in row_color or row_color in c:
                img_files = files
                break
        if not img_files:
            img_files = list(color_images.values())[0] if color_images else []
        jpg_file = img_files[0] if img_files else ""

        if not jpg_file:
            continue

        await close_open_modals(target)
        await asyncio.sleep(0.3)

        async def _count_images():
            """当前SKC行图片数量"""
            return await target.evaluate(f"""()=>{{
                var t=[...document.querySelectorAll("table")].find(x=>x.innerText.includes("SKC"));
                if(!t) return -1;
                var rows=t.querySelectorAll("tbody tr");
                if({ri}>=rows.length) return -1;
                return rows[{ri}].querySelectorAll(".image-box>*").length;
            }}""")

        def _poll_count(expected, timeout=10, interval=0.1):
            """轮询直到图片数量达到预期"""
            async def poll():
                for _ in range(int(timeout/interval)):
                    c = await _count_images()
                    if c == expected: return True
                    await asyncio.sleep(interval)
                return False
            return poll()

        # ===== 1. 记录原始数量 =====
        init_count = await _count_images()
        if init_count < 1:
            print(f"  Row {ri} ({row_color}): no images, skipping")
            continue

        # ===== 2. 删除第一张图 =====
        deleted = await target.evaluate(f"""()=>{{
            var rows=[...document.querySelectorAll("table")].find(x=>x.innerText.includes("SKC"))
                ?.querySelectorAll("tbody tr");
            if(!rows||{ri}>=rows.length) return false;
            var firstImg=rows[{ri}].querySelector(".image-box>.single-image,.image-box>*");
            if(!firstImg) return false;
            var delBtn=firstImg.querySelector(".icon_delete,[class*=delete]");
            if(delBtn){{ delBtn.click(); return true; }}
            // 向上找
            var el=firstImg;
            for(var i=0;i<5&&!delBtn&&el;i++){{
                delBtn=el.querySelector(".icon_delete,[class*=delete]");
                el=el.parentElement;
            }}
            if(delBtn){{ delBtn.click(); return true; }}
            return false;
        }}""")
        if not deleted:
            print(f"  Row {ri} ({row_color}): delete btn not found")
            continue

        # ===== 3. 等删除确认弹窗 → 点确定 =====
        for _ in range(15):
            confirmed = await target.evaluate("""()=>{
                var modal=document.querySelector(".ant-modal,.el-dialog,[class*=dialog],[class*=confirm]");
                if(!modal) return false;
                var btn=modal.querySelector("button.ant-btn-primary,.el-button--primary");
                if(!btn){
                    [...modal.querySelectorAll("button,a,span")].forEach(b=>{
                        var t=(b.textContent||'').trim();
                        if(t==="确定"||t==="确认"||t==="删除") btn=b;
                    });
                }
                if(btn){ btn.click(); return true; }
                return false;
            }""")
            if confirmed: break
            await asyncio.sleep(0.3)

        # ===== 4. 轮询直到少一张 =====
        if not await _poll_count(init_count - 1, timeout=10):
            print(f"  [FAIL] Row {ri}: delete count mismatch, will refresh page")
            await target.evaluate("location.reload()")
            return False

        # ===== 5. 上传新图 =====
        await btns.nth(ri).click()
        await asyncio.sleep(0.2)

        try:
            async with target.expect_file_chooser(timeout=5000) as fc_info:
                item = target.locator(".ant-dropdown-menu-item").filter(has_text="本地图片").first
                if await item.count() > 0:
                    await item.click()
                else:
                    dd = target.locator(".ant-dropdown:visible").first
                    if await dd.count() > 0:
                        await dd.locator(".ant-dropdown-menu-item").first.click()
            fc = await fc_info.value
            await fc.set_files(jpg_file)
        except:
            print(f"  [FAIL] Row {ri}: upload failed, will refresh page")
            await target.evaluate("location.reload()")
            return False

        # ===== 6. 轮询直到数量回到init_count =====
        if not await _poll_count(init_count, timeout=15, interval=0.1):
            print(f"  [FAIL] Row {ri}: upload count mismatch, will refresh page")
            await target.evaluate("location.reload()")
            return False

        # ===== 7. 拖动新图到第一位 =====
        d = await target.evaluate(f"""()=>{{
            var tt=[...document.querySelectorAll("table")].find(x=>x.innerText.includes("SKC"));
            if(!tt)return JSON.stringify({{e:1}});
            var r=tt.querySelectorAll("tbody tr")[{ri}];
            var im=r.querySelector(".image-box")?.children;
            if(!im||im.length<2)return JSON.stringify({{e:2}});
            var l=im[im.length-1].getBoundingClientRect();
            var f=im[0].getBoundingClientRect();
            return JSON.stringify({{fx:l.x+l.width/2,fy:l.y+l.height/2,tx:f.x+f.width/2,ty:f.y+f.height/2}});
        }}""");
        d2 = _j.loads(d) if isinstance(d, str) else {}
        if "e" not in d2:
            await target.mouse.move(d2["fx"], d2["fy"])
            await asyncio.sleep(0.1)
            await target.mouse.down()
            for s in range(1, 11):
                await target.mouse.move(
                    d2["fx"]+(d2["tx"]-d2["fx"])*s/10,
                    d2["fy"]+(d2["ty"]-d2["fy"])*s/10
                )
                await asyncio.sleep(0.03)
            await target.mouse.up()

        # ===== 8. 最终核对 =====
        final_count = await _count_images()
        if final_count == init_count:
            print(f"  Row {ri} ({row_color}): OK ({os.path.basename(jpg_file)})")
        else:
            print(f"  [FAIL] Row {ri}: final count {final_count}!={init_count}, will refresh page")
            await target.evaluate("location.reload()")
            return False

        await close_open_modals(target)
        await asyncio.sleep(0.3)

    # 刷新素材图
    ref_el = target.locator(".material-img-module .attach-icons[title='刷新']").first
    if await ref_el.count() > 0 and await ref_el.is_visible():
        await ref_el.click()




async def do_publish_product(target):
    """发布产品:hover 发布 → 立即发布 → 关闭弹窗."""
    await target.bring_to_front()
    await target.evaluate("window.scrollTo(0, 0)")
    await asyncio.sleep(0.5)
    
    pub_btn = target.locator("button").filter(has_text="发布").first
    if await pub_btn.count() > 0:
        await pub_btn.hover()
        await asyncio.sleep(0.5)
        
        try:
            item = target.locator(".ant-dropdown-menu-item").filter(has_text="立即发布").first
            await item.wait_for(state="visible", timeout=5000)
            await item.click()
            await asyncio.sleep(2)
        except:
            await pub_btn.click()
            await asyncio.sleep(1)
        
        # Close result dialog
        try:
            close_btn = target.locator(".ant-modal-close, .ant-modal-footer button").first
            if await close_btn.count() > 0:
                await close_btn.click()
        except:
            pass

async def do_fill_skc_codes(target, sku: str):
    """SKC 货号:填入 skuAttrCode → 一键生成 → 弹窗设 SKC.
    修复:(2026-06-08)所有可见input全部填写;JS原生设置+事件派发确保React更新.
    """
    await target.bring_to_front()
    
    # 1. 遍历所有 skuAttrCode 输入框填入货号
    count = await target.locator("input[class*=skuAttrCode]").count()
    for i2 in range(count):
        inp = target.locator("input[class*=skuAttrCode]").nth(i2)
        await inp.click()
        await inp.press("Control+a")
        await inp.press("Delete")
        # 使用 JS 设置确保值更新
        await target.evaluate(f"""
            ({{index}}) => {{
                const inputs = document.querySelectorAll('input[class*=skuAttrCode]');
                if (inputs[index]) {{
                    inputs[index].value = '{sku}';
                    inputs[index].dispatchEvent(new Event('input', {{ bubbles: true }}));
                    inputs[index].dispatchEvent(new Event('change', {{ bubbles: true }}));
                }}
            }}
        """, {"index": i2});
        await asyncio.sleep(0.1)
    
    # 2. 点击"一键生成"(只点纯文本精确匹配,排除"一键生成·高级")
    await target.evaluate("""() => {
        var all = document.querySelectorAll("*");
        for(var x of all){
            if(x.innerText && x.innerText.trim() === "一键生成"){
                x.click();
                return true;
            }
        }
        return false;
    }""")
    await asyncio.sleep(0.5)
    
    # 3. 等待弹窗,填入 SKC 点"设置"
    # 修复:所有操作限制在弹窗内部;所有可见input全部填写;JS确保事件派发
    found_modal = None
    # 尝试多个弹窗选择器
    modal_selectors = [
        ".ant-modal",
        ".product-ref-modal",
        ".ant-modal-wrap",
        "[class*='modal']",
    ]
    for _try in range(30):  # 最多等 30×0.5s = 15s
        for sel in modal_selectors:
            try:
                m = target.locator(sel).first
                if await m.is_visible():
                    # 确认是 SKC 弹窗:包含 input 和按钮
                    has_input = await m.locator("input").count() > 0
                    has_btn = await m.locator("button").count() > 0
                    if has_input and has_btn:
                        found_modal = m
                        break
            except:
                continue
        if found_modal:
            break
        await asyncio.sleep(0.5)

    if found_modal:
        # 在弹窗内部找所有可见input，全部填上SKU
        await found_modal.evaluate(f"""
            (modal) => {{
                const inputs = modal.querySelectorAll('input:not([type=hidden])');
                inputs.forEach(inp => {{
                    inp.value = '{sku}';
                    inp.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    inp.dispatchEvent(new Event('change', {{ bubbles: true }}));
                }});
            }}
        """);
        await asyncio.sleep(0.5);
        # 找确认/设置按钮点击
        btns = found_modal.locator("button")
        for bi in range(await btns.count()):
            txt = await btns.nth(bi).inner_text()
            if txt.strip() in ("设置", "确定", "确认", "保存"):
                await btns.nth(bi).click()
                await asyncio.sleep(1)
                break
        print(f"  SKC modal handled: filled {sku} (all visible inputs)")
    else:
        # 降级:用 JS 直接找弹窗
        print(f"  [WARN] SKC modal not found via selectors, trying JS fallback...");
        handled = await target.evaluate(f"""() => {{
            // 找所有可见的弹窗/对话框
            var candidates = document.querySelectorAll('.ant-modal, .ant-modal-wrap, .ant-modal-root, [role=dialog], [class*=popup], [class*=overlay]');
            for(var m of candidates) {{
                if(m.offsetParent === null) continue;
                var inputs = m.querySelectorAll('input:not([type=hidden])');
                if(inputs.length === 0) continue;
                // 所有可见input都填上
                inputs.forEach(function(inp) {{
                    try {{
                        inp.value = '{sku}';
                        inp.dispatchEvent(new Event('input', {{bubbles:true}}));
                        inp.dispatchEvent(new Event('change', {{bubbles:true}}));
                    }} catch(e){{}}
                }});
                var btns = m.querySelectorAll('button');
                for(var b of btns) {{
                    var t = (b.textContent||'').trim();
                    if(t === '设置' || t === '确定' || t === '确认') {{
                        setTimeout(function(){{ b.click(); }}, 200);
                        return true;
                    }}
                }}
            }}
            return false;
        }}""");
        if handled:
            await asyncio.sleep(1)
            print(f"  SKC modal handled via JS fallback (all inputs filled)")
        else:
            print(f"  [ERROR] SKC modal not found at all, page may be stuck")



async def close_open_modals(page):
    try:
        await page.evaluate('''() => {
            var modals = document.querySelectorAll(".ant-modal-wrap, .ant-modal-root, .ant-modal");
            modals.forEach(function(m){
                if(m.offsetParent !== null){
                    var closeBtn = m.querySelector(".ant-modal-close");
                    if(closeBtn) closeBtn.click();
                    else m.style.display = "none";
                }
            });
        }''');
        await asyncio.sleep(0.5)
    except:
        pass








async def do_pre_publish_check(target):
    await target.bring_to_front()
    await target.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    await asyncio.sleep(1)
    print("  Pre-publish check done")


async def do_select_category(target, browser_ctx):
    '''Select day category. Tree is fully expanded on click.'''
    from datetime import datetime
    now = datetime.now()
    year = str(now.year)
    month_label = str(now.month) + chr(26376)
    day = str(now.day).zfill(2)
    await target.bring_to_front()
    await target.evaluate("window.scrollTo(0, 1500)")
    await asyncio.sleep(1)
    await close_open_modals(target)

    # 1. Click category area
    sel = '#dxmInfo > div.form-card-content > div > form > div:nth-child(1) > div > div.ant-col.ant-form-item-control.css-1oz1bg8 > div > div > div > div > div'
    try:
        await target.locator(sel).first.click()
        await asyncio.sleep(1.5)
    except:
        print("  Category click failed")
        return

    # 2. Get tree names
    tree_names = []
    try:
        raw = await target.evaluate('''() => {
            var items = document.querySelectorAll(".categories-item");
            var names = [];
            for(var i=0;i<items.length;i++){
                var t=items[i].querySelector(".label-title");
                if(t) names.push((t.getAttribute("title")||t.textContent||"").trim());
            }
            return JSON.stringify(names);
        }''');
        import json as _j
        if raw: tree_names = _j.loads(raw)
    except: pass
    print(f"  Tree: {tree_names}")

    # 3. Select day directly if exists
    if day in tree_names:
        di = target.locator('[title="' + day + '"]').first
        if await di.count() > 0:
            await di.locator('xpath=..').click()
            await asyncio.sleep(0.5)
        return

    # 4. Create via management modal
    mgmt = target.get_by_text("+ " + chr(31649)+chr(29702)+chr(20998)+chr(31867)).first
    if await mgmt.count() > 0:
        await mgmt.click()
        await asyncio.sleep(2)
        for idx, level in enumerate([year, month_label, day]):
            pn = ["全部分类", year, month_label][idx]
            await target.evaluate('(function() {\n' +
                'var items = document.querySelectorAll(".ant-modal .categories-item");\n' +
                'for(var i=0;i<items.length;i++){\n' +
                'var t=items[i].querySelector(".label-title");\n' +
                'var title=t?(t.getAttribute("title")||"").trim():"";\n' +
                'if(title==="' + pn + '"){\n' +
                'var btn=items[i].querySelector(".action_icon.add, .option-box a");\n' +
                'if(btn){btn.click();return true;}\n' +
                '}\n' +
                '}\n' +
                'return false;\n' +
                '})()\n')
            await asyncio.sleep(0.5)
            inp = target.locator('input[type=text]').last
            if await inp.count() > 0:
                await inp.fill(level)
                await inp.press('Enter')
                await asyncio.sleep(0.5)

    # 5. Close modal, select day
    await close_open_modals(target)
    try:
        await target.locator(sel).first.click()
        await asyncio.sleep(1)
    except: pass
    di = target.locator('[title="' + day + '"]').first
    if await di.count() > 0:
        await di.locator('xpath=..').click()
        await asyncio.sleep(0.5)
    await close_open_modals(target)
async def ensure_category_v3(page, levels, in_modal=False):
    parent_name = "\u5168\u90e8\u5206\u7c7b"
    for level in levels:
        node = await find_node_by_text(page, level)
        if not node and in_modal:
            node = await find_node_by_text(page, level, container=page.locator(".ant-modal").first)
        if node is not None:
            fold = node.locator(".fold-icon").first
            try:
                if await fold.is_visible():
                    await click_safe(fold, parent=node)
            except:
                pass
        else:
            parent_node = await find_node_by_text(page, parent_name)
            if not parent_node and in_modal:
                parent_node = await find_node_by_text(page, parent_name, container=page.locator(".ant-modal").first)
            if parent_node is None:
                print(f"Parent not found: {parent_name}")
                return False
            add_btn = await find_action_in_node(parent_node, "add")
            if add_btn is None or not await click_safe(add_btn, parent=parent_node):
                print(f"Add btn not found: {parent_name}")
                return False
            await asyncio.sleep(0.5)
            inp = page.locator("input[type=text]").last
            if await inp.count() > 0:
                await inp.fill(level)
                await inp.press("Enter")
                await asyncio.sleep(0.5)
        parent_name = level
    return True
