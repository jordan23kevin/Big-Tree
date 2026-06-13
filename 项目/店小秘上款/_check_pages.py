import json, urllib.request
resp = urllib.request.urlopen("http://127.0.0.1:9222/json", timeout=5)
pages = json.loads(resp.read())
for p in pages:
    url = p.get("url","")
    if "popTemu" in url or "doubao" in url.lower():
        print(f"  {p.get('title','')[:35]} | {url[:70]}")
