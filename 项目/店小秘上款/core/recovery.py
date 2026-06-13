"""recovery.py - V3 UI自愈引擎

职责：
1. UI变动自动检测（scan -> compare -> detect）
2. selector失效自动修复（fallback chain + rescore）
3. workflow适配支持（报告可用UI路径）

执行模型：
state -> workflow -> actions -> recovery -> state

严格边界：
- 不直接操作页面（调用 browser_ops）
- 不参与流程调度（不调用 workflow）
- 只做检测、修复、报告
"""

import json
import os
import time
from datetime import datetime
from typing import Optional

PAGE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "页面元素")
STATE_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets")


def _page_index_path(page_name: str) -> str:
    return os.path.join(PAGE_DIR, page_name)


def load_page_index(page_name: str) -> dict:
    path = _page_index_path(page_name)
    if not os.path.exists(path):
        return {"version": "0.0", "last_updated": None, "elements": []}
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
        return _parse_index_md(content)
    except Exception:
        return {"version": "0.0", "last_updated": None, "elements": []}


def _parse_index_md(content: str) -> dict:
    lines = content.strip().split("\n")
    version = "0.0"
    last_updated = None
    elements = []
    for line in lines:
        if line.startswith("# version:"):
            version = line.split(":", 1)[1].strip()
        elif line.startswith("# last_updated:"):
            last_updated = line.split(":", 1)[1].strip()
        elif line.startswith("#") or not line.strip():
            continue
        elif "|" in line:
            parts = [p.strip() for p in line.split("|")]
            if len(parts) >= 4:
                elements.append({
                    "id": parts[0].strip("# "),
                    "path": parts[1],
                    "selector": parts[2],
                    "label": parts[3],
                    "fallback": parts[4] if len(parts) > 4 else "",
                    "status": parts[5] if len(parts) > 5 else "active"
                })
    return {"version": version, "last_updated": last_updated, "elements": elements}


def save_page_index(page_name: str, index: dict) -> None:
    path = _page_index_path(page_name)
    lines = [
        f"# PAGE | {page_name.replace('.md','')} | v{index.get('version','0.0')}",
        f"# last_updated: {datetime.now().isoformat()}",
        f"# elements: {len(index.get('elements',[]))}",
        "",
        "#ID | UI路径 | selector | fallback | status",
        ""
    ]
    for el in index.get("elements", []):
        fb = el.get("fallback", "")
        st = el.get("status", "active")
        lines.append(f"{el['id']} | {el['path']} | {el['selector']} | {fb} | {st}")
    os.makedirs(PAGE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def scan_page_dom(js_func) -> list:
    scan_js = """(function(){
        var results = [];
        var selectors = "a, button, input, textarea, select, [role=button], [role=link], [role=tab], [role=menuitem], [role=option]";
        var all = document.querySelectorAll(selectors);
        for(var i=0;i<all.length;i++){
            var el = all[i];
            if(el.offsetParent === null && el.tagName !== 'INPUT') continue;
            var txt = (el.textContent||"").trim().slice(0,60);
            var tag = el.tagName.toLowerCase();
            var href = el.getAttribute("href") || "";
            var placeholder = el.getAttribute("placeholder") || "";
            var aria_label = el.getAttribute("aria-label") || "";
            var role = el.getAttribute("role") || "";
            var etype = el.getAttribute("type") || "";
            var el_id = el.getAttribute("id") || "";
            var cls = (el.className || "").slice(0,60);
            var sel = "";
            if(href && href.indexOf("javascript")!==0 && tag==="a") sel = 'a[href="'+href+'"]';
            else if(el_id) sel = "#"+el_id;
            else if(placeholder) sel = tag+'[placeholder="'+placeholder+'"]';
            else if(aria_label) sel = tag+'[aria-label="'+aria_label+'"]';
            else if(txt && (tag==="a"||tag==="button")) sel = tag+':has-text("'+txt.slice(0,20)+'")';
            else if(etype) sel = tag+'[type="'+etype+'"]';
            else sel = tag;
            function getXPath(el2){
                if(el2.id) return '//*[@id="'+el2.id+'"]';
                var parts = [];
                while(el2 && el2.nodeType === 1){
                    var idx = 1;
                    var sib = el2.previousSibling;
                    while(sib){if(sib.nodeType===1 && sib.tagName===el2.tagName) idx++; sib=sib.previousSibling;}
                    var tagName = el2.tagName.toLowerCase();
                    parts.unshift(tagName+'['+idx+']');
                    el2 = el2.parentElement;
                }
                return '/'+parts.join('/');
            }
            var xp = getXPath(el);
            results.push({
                tag:tag, text:txt, role:role, aria_label:aria_label,
                selector:sel, href:href, type:etype, xpath:xp,
                cls:cls, placeholder:placeholder
            });
        }
        return JSON.stringify(results);
    })()"""
    raw = js_func(scan_js)
    if not raw:
        return []
    try:
        return json.loads(raw)
    except:
        return []


def find_element_by_text(js_func, text: str) -> Optional[dict]:
    elements = scan_page_dom(js_func)
    for el in elements:
        if text in el.get("text", ""):
            return el
    return None


def find_element_by_label(js_func, label: str) -> Optional[dict]:
    elements = scan_page_dom(js_func)
    for el in elements:
        t = el.get("text", "")
        al = el.get("aria_label", "")
        ph = el.get("placeholder", "")
        if label in t or label in al or label in ph:
            return el
    return None


def auto_repair_selector(js_func, failed_selector: str, context: dict = None) -> Optional[str]:
    elements = scan_page_dom(js_func)
    label = (context or {}).get("label", "")
    text = (context or {}).get("text", "")
    if text:
        for el in elements:
            if el.get("text") and text in el["text"]:
                return el["selector"]
    if label:
        for el in elements:
            t = el.get("text", "")
            al = el.get("aria_label", "")
            if label in t or label in al:
                return el["selector"]
    known_pages = ["Temu在线商品列表.md", "Temu添加产品页面.md"]
    for pname in known_pages:
        idx = load_page_index(pname)
        for entry in idx.get("elements", []):
            if entry.get("selector") == failed_selector:
                candidate = find_element_by_text(js_func, entry.get("label", ""))
                if candidate:
                    return candidate["selector"]
    return None


def build_fallback_chain(js_func, element_info: dict) -> list:
    chain = []
    text = element_info.get("text", "")
    role = element_info.get("role", "")
    aria = element_info.get("aria_label", "")
    sel = element_info.get("selector", "")
    xp = element_info.get("xpath", "")
    tag = element_info.get("tag", "")
    if text and tag in ("a", "button"):
        chain.append(f'{tag}:has-text("{text[:20]}")')
    if role and aria:
        chain.append(f'[role="{role}"][aria-label="{aria}"]')
    elif role:
        chain.append(f'[role="{role}"]')
    elif aria:
        chain.append(f'[aria-label="{aria}"]')
    if sel:
        chain.append(sel)
    if xp:
        chain.append(f"xpath={xp}")
    return chain


def detect_ui_changes(js_func, page_name: str) -> dict:
    index = load_page_index(page_name)
    current = scan_page_dom(js_func)
    result = {
        "changed": False,
        "added": [],
        "removed": [],
        "selector_changed": [],
        "version": index.get("version", "0.0")
    }
    current_map = {}
    for el in current:
        key = f"{el['tag']}:{el['text'][:20]}"
        current_map[key] = el
    idx_map = {}
    for entry in index.get("elements", []):
        key = f"{entry.get('selector','').split(':')[0]}:{entry.get('label','')[:20]}"
        idx_map[entry["id"]] = {"key": key, "entry": entry}
    for eid, info in idx_map.items():
        if info["key"] not in current_map:
            found = False
            for ck, cv in current_map.items():
                cv_text = cv.get("text", "")
                entry_label = info["entry"].get("label", "")
                if entry_label and cv_text and entry_label[:10] in cv_text:
                    result["selector_changed"].append({
                        "id": eid,
                        "old_selector": info["entry"]["selector"],
                        "new_selector": cv["selector"],
                        "label": entry_label
                    })
                    found = True
                    break
            if not found:
                result["removed"].append({"id": eid, "label": info["entry"].get("label","")})
    if result["added"] or result["removed"] or result["selector_changed"]:
        result["changed"] = True
    return result


def apply_repair(js_func, page_name: str, repair_info: dict) -> bool:
    index = load_page_index(page_name)
    old_version = index.get("version", "0.0")
    parts = old_version.split(".")
    if len(parts) == 2:
        new_version = f"{parts[0]}.{int(parts[1]) + 1}"
    else:
        new_version = "1.0"
    index["version"] = new_version
    for change in repair_info.get("selector_changed", []):
        for el in index.get("elements", []):
            if el["id"] == change["id"]:
                el["old_selector"] = el["selector"]
                el["selector"] = change["new_selector"]
                el["status"] = "repaired"
                el["repaired_at"] = datetime.now().isoformat()
    for rem in repair_info.get("removed", []):
        for el in index.get("elements", []):
            if el["id"] == rem["id"]:
                el["status"] = "removed"
    save_page_index(page_name, index)
    return True


def get_active_selectors(page_name: str, status: str = "active") -> list:
    index = load_page_index(page_name)
    return [e for e in index.get("elements", []) if e.get("status") == status]


def get_selector_by_label(page_name: str, label: str) -> Optional[str]:
    index = load_page_index(page_name)
    for el in index.get("elements", []):
        if el.get("label") == label and el.get("status") in ("active", "repaired"):
            return el.get("selector")
    return None


def get_page_version(page_name: str) -> str:
    return load_page_index(page_name).get("version", "0.0")


def ensure_page_index_exists(page_name: str, elements: list) -> str:
    path = _page_index_path(page_name)
    if os.path.exists(path):
        return load_page_index(page_name).get("version", "0.0")
    index = {"version": "1.0", "last_updated": datetime.now().isoformat(), "elements": elements}
    save_page_index(page_name, index)
    return "1.0"


def get_repair_stats() -> dict:
    state_path = os.path.join(STATE_DIR, "state.json")
    if not os.path.exists(state_path):
        return {"total_repairs": 0, "pages": {}}
    try:
        with open(state_path, "r", encoding="utf-8") as f:
            st = json.load(f)
        return st.get("v3_recovery", {"total_repairs": 0, "pages": {}})
    except:
        return {"total_repairs": 0, "pages": {}}