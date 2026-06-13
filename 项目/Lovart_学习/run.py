import json, re, time, sys, base64, hashlib, glob as _glob
from pathlib import Path
from playwright.sync_api import sync_playwright
PROMPT=Path(_glob.glob(r"E:\Codex\skills\lovart-skill\prompts\*.md")[0])
SRC=Path(r"D:\Semems\2印花\ai")
OUT=SRC/"Lovart"
ARCHIVE=SRC/"归档"
TRACK=SRC/".lovart_track.json"
pt=PROMPT.read_text(encoding="utf-8")
pt=re.sub(r"^#{1,6}\s+","",pt,flags=re.MULTILINE)
pt=re.sub(r"\*{1,2}(.+?)\*{1,2}",r"\1",pt)
pt=re.sub(r"`(.+?)`",r"\1",pt)
pt=pt.strip()
OUT.mkdir(parents=True,exist_ok=True)
ARCHIVE.mkdir(parents=True,exist_ok=True)

# ===== 积分与成本常量 =====
CREDITS_PER_IMAGE = 3     # 每生成一张图消耗的积分
MIN_CREDITS = 3           # 最低积分阈值（低于此值停止）
COST_TARGET = 3           # 上传1张参考图后 submit 按钮应显示的值
GENERATION_TIMEOUT = 60   # 等待单次生成的最长秒数
UPLOAD_RETRIES = 3        # 上传失败最大重试次数
# =========================

def md5(p): return hashlib.md5(Path(p).read_bytes()).hexdigest()
def get_c(p):
    """读取用户当前积分余额。返回整数，失败返回 -1。"""
    try:
        t=p.locator("[data-testid='user-profile-trigger']").first.text_content()
        return int(''.join(c for c in t if c.isdigit()))
    except: return -1
def get_cost(p):
    """读取 submit 按钮上的预计消耗积分。
    返回:
      3  = 检测到 1 张参考图（正常上传完成）
      0  = 未检测到图片
      >3 = 有多张参考图（需要清理）
    """
    try:
        t=p.locator("[data-testid='agent-image-generator-submit-button']").first.text_content()
        n=int(''.join(c for c in t if c.isdigit()))
        return n if 0<n<100 else 0
    except: return 0
def check_error(p):
    try:
        msg=p.locator('[data-testid*="agent-message"]').last
        if msg.count()>0:
            text=(msg.text_content() or "").lower()
            if any(kw in text for kw in["error","错误","failed","失败","sorry","抱歉"]): return True
    except: pass
    return False
sys.stdout.reconfigure(encoding="utf-8")
while True:
    # 每次循环重新连接 CDP，断线自动重连
    try:
        pw = sync_playwright().__enter__()
        b = pw.chromium.connect_over_cdp("http://localhost:9222")
        p = [pg for pg in b.contexts[0].pages if "canvas" in pg.url][-1]
        project_url = p.url
    except Exception as e:
        print(f"CDP connect failed: {e}, retry in 10s", flush=True)
        time.sleep(10)
        continue
    
    try:
        track=json.loads(TRACK.read_text()) if TRACK.exists() else {"done":[],"credits_start":0,"credits_end":0}
        done=track["done"]
        # Archive any files already tracked but still in source
        for f in list(SRC.iterdir()):
            if f.suffix.lower() in {'.png','.jpg','.jpeg','.webp','.bmp'} and hashlib.md5(f.read_bytes()).hexdigest() in done:
                try: f.replace(ARCHIVE/f.name)
                except: f.replace(ARCHIVE/f'{f.stem}_{int(time.time())}{f.suffix}')
        imgs=sorted([f for f in SRC.iterdir() if f.suffix.lower() in{".png",".jpg",".jpeg",".webp",".bmp"}])
        todo=[img for img in imgs if md5(img) not in done]
        if not todo: time.sleep(10); continue
        credits=get_c(p)
        if 0 < credits < MIN_CREDITS: print(f"Credits {credits} < {MIN_CREDITS}, pause 60s",flush=True); time.sleep(60); continue
        track["credits_start"]=credits; TRACK.write_text(json.dumps(track,indent=2))
        print(f"New: {len(todo)}  Balance: {credits}",flush=True)
        for i,img in enumerate(todo):
            ref=str(img); h=md5(img)
            if (ARCHIVE/img.name).exists():
                print(f"  Already in archive - skip",flush=True); done.append(h); continue
            print(f"[{i+1}/{len(todo)}] {img.name}",flush=True)
            uploaded=False
            prompt_sent=False
            for retry in range(UPLOAD_RETRIES):
                if not uploaded:
                    try:
                        for sel in ['button:has-text("跳过")','[role="dialog"] button[aria-label="Close"]','[role="dialog"] button:last-child']:
                            btn=p.locator(sel).first
                            if btn.count()>0 and btn.is_visible(): btn.click(); p.wait_for_timeout(500)
                        before=len(p.locator("img").all())
                        p.locator('span:has-text("参考图")').first.click(); p.wait_for_timeout(2000)
                        with p.expect_file_chooser(timeout=15000) as fc:
                            p.locator('text="从本地上传图片"').first.click()
                        fc.value.set_files(ref)
                        time.sleep(0.5)
                        for _ in range(20):
                            time.sleep(1)
                            if len(p.locator("img").all())>before: uploaded=True; print("  Uploaded",flush=True); break
                        if not uploaded: print("  Upload timeout",flush=True); break
                    except Exception as e: print(f"  Upload fail: {e}",flush=True); break
                    # Wait for cost to update to 3 (image detected)
                    # Read initial cost, then wait for it to refresh and stabilize at 3
                    init_cost=get_cost(p)
                    for _ in range(5):
                        time.sleep(1)
                        cost=get_cost(p)
                        if cost!=init_cost and cost==COST_TARGET: break
                    if cost<COST_TARGET:
                        print(f"  Cost {cost} < 3 - no image detected, skip",flush=True)
                        break
                    if cost>COST_TARGET:
                        print(f"  Cost {cost} > 3, reloading page to clear ref images...",flush=True)
                        p.reload()
                        try:
                            p.wait_for_selector("[data-testid='canvas']", timeout=15000)
                        except:
                            for pg in b.contexts[0].pages:
                                if "canvas" in pg.url and "projectId" in pg.url:
                                    p = pg
                                    break
                            p.wait_for_selector("[data-testid='canvas']", timeout=15000)
                        p.wait_for_timeout(2000)
                        # 刷新后质量恢复默认，重新设为低:1:1:1img
                        try:
                            p.locator("[data-testid='agent-image-generator-multi-params-button']").first.click()
                            p.wait_for_timeout(2000)
                            p.locator('button:has-text("低")').first.click()
                            p.wait_for_timeout(500)
                            p.keyboard.press("Escape")
                            p.wait_for_timeout(500)
                            p.keyboard.press("Escape")
                            p.wait_for_timeout(500)
                            print(f"  Settings reset to low/1:1/1img",flush=True)
                        except Exception as ex:
                            print(f"  Settings reset failed: {ex}",flush=True)
                        continue
                if not prompt_sent:
                    time.sleep(1)
                    try:
                        p.locator("textarea").first.fill(pt); p.keyboard.press("Enter")
                        prompt_sent=True
                    except: print("  Input fail",flush=True); break
                else:
                    time.sleep(1)
                pre=get_c(p)
                for _ in range(GENERATION_TIMEOUT):
                    time.sleep(1)
                    if get_c(p)<pre:
                        print(f"  Done",flush=True); done.append(h)
                        track["credits_end"]=get_c(p); TRACK.write_text(json.dumps(track,indent=2))
                        try: img.replace(ARCHIVE/img.name); print(f"  Archived",flush=True)
                        except: img.replace(ARCHIVE/f"{img.stem}_{int(time.time())}{img.suffix}")
                        break
                    pass  # no error check - rely on timeout + retry
                else: continue
                break
            else: print(f"  Skip",flush=True)
            if h in done:
                credits=get_c(p)
                if 0 < credits < MIN_CREDITS: print(f"Credits {credits} < {MIN_CREDITS}, pause 60s",flush=True); time.sleep(60); continue
        for j,im in enumerate(p.locator("[data-testid='canvas'] img").all()):
            try:
                src=im.get_attribute("src")
                if src:
                    src=src.split("?")[0]
                    data=p.evaluate("""async(u)=>{const r=await fetch(u);const b=await r.blob();return await new Promise((rs,rj)=>{const rd=new FileReader();rd.onload=()=>rs(rd.result.split(',')[1]);rd.onerror=rj;rd.readAsDataURL(b)})}""",src)
                    Path(str(OUT/f"img_{j+1:02d}.png")).write_bytes(base64.b64decode(data))
                    print(f"  [{j+1}] ok",flush=True)
            except: pass
        if get_c(p)<MIN_CREDITS: print(f"Balance {get_c(p)} < {MIN_CREDITS}, pause 60s",flush=True); time.sleep(60); continue
        print("Done, monitoring...",flush=True)
    except Exception as e:
        print(f"Processing error: {e}, reconnecting...", flush=True)
    finally:
        try: pw.__exit__(None, None, None)
        except: pass