# 运行规范: E:\Codex\完美运行脚本\去背变清晰\运行规范.md
# 每次运行前必须阅读该规范
"""美图秀秀 v3.0 — 日期命名 + MD5追踪 + 归档"""
import ctypes, time, subprocess, os, sys, io, json, hashlib
from ctypes import wintypes
from PIL import Image

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
try: sys.stdout.reconfigure(line_buffering=True)
except: pass

u = ctypes.windll.user32

# ── 路径 ────────────────────────────────────────────
SRC = r"D:\Semems\2印花\ai\Lovart"
DST_SAVE = os.path.join(SRC, "已处理")
DST_ARCHIVE = os.path.join(SRC, "美图秀秀去背已归档")
DST_OAI = r"D:\Semems\0AI"
CFG = r"E:\Codex\完美运行脚本\去背变清晰\meitu_coords.json"
EXE = r"D:\Program Files\MeituApp\MeituApp\XiuXiu\XiuXiu.exe"
TRACK = os.path.join(SRC, ".meitu_track.json")
MIN_W, MIN_H = 4000, 4000
TODAY = time.strftime("%y%m%d")

# ── 加载坐标配置 ────────────────────────────────────
with open(CFG, "r", encoding="utf-8-sig") as f:
    cfg = json.load(f)
ref = cfg["reference"]
REF_W = ref["window"]["width"]
REF_H = ref["window"]["height"]

# ── 窗口/坐标工具 ────────────────────────────────────
def fm():
    f=[None]
    def ep(h,l):
        b=ctypes.create_unicode_buffer(256); u.GetWindowTextW(h,b,256)
        if b.value and ("美圖" in b.value or "美图" in b.value): f[0]=h; return False
        return True
    W=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    u.EnumWindows(W(ep),0); return f[0]

def gr(h):
    r=wintypes.RECT(); u.GetWindowRect(h,ctypes.byref(r)); return r

def restore(h):
    u.ShowWindow(h, 9); time.sleep(0.1)

def kd(k): u.keybd_event(k,0,0,0)
def ku(k): u.keybd_event(k,0,2,0)
def ks():
    kd(0x11); time.sleep(0.02); kd(0x53); time.sleep(0.02)
    ku(0x53); time.sleep(0.02); ku(0x11)
def kw():
    kd(0x11); time.sleep(0.02); kd(0x57); time.sleep(0.02)
    ku(0x57); time.sleep(0.02); ku(0x11)
def ps(txt):
    subprocess.run(["powershell","-Command","Set-Clipboard -Value '"+txt+"'"],capture_output=True,timeout=5)
    time.sleep(0.05)
    kd(0x11); time.sleep(0.01); kd(0x56); time.sleep(0.01)
    ku(0x56); time.sleep(0.01); ku(0x11)

def focus(h): u.SetForegroundWindow(h); time.sleep(0.15)

def find_savedlg():
    """Find Meitu save/export dialog. Ctrl+S must be verified before save clicks."""
    found = [None]
    def ep(h,l):
        cls = ctypes.create_unicode_buffer(128); u.GetClassNameW(h, cls, 128)
        ttl = ctypes.create_unicode_buffer(256); u.GetWindowTextW(h, ttl, 256)
        if u.IsWindowVisible(h):
            cv = cls.value or ""; tv = ttl.value or ""
            if "ToolSa" in cv or "保存" in tv or "导出" in tv or "另存" in tv:
                found[0] = h
                return False
        return True
    W = ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    u.EnumWindows(W(ep), 0)
    return found[0]

def wait_save_dialog(timeout=6):
    end = time.time() + timeout
    while time.time() < end:
        h = find_savedlg()
        if h:
            return h
        time.sleep(0.15)
    return None

def ck(h, name):
    restore(h); focus(h)
    c = ref["clicks"][name]
    r = gr(h)
    w = r.right - r.left; hh = r.bottom - r.top
    if c.get("type") == "abs":
        # 旧 abs 坐标是在参考窗口(left=1280, top=0, 1280x1440)下量的屏幕点。
        # 这里统一转成参考窗口内相对偏移，再按当前窗口 rect 换算，避免窗口位置变化点歪。
        ref_win = ref["window"]
        rel_x = c["abs_x"] - ref_win.get("left", 0)
        rel_y = c["abs_y"] - ref_win.get("top", 0)
    else:
        rel_x = c["rel_x"]
        rel_y = c["rel_y"]
    sx = int(r.left + rel_x * w / REF_W)
    sy = int(r.top + rel_y * hh / REF_H)
    u.SetCursorPos(sx, sy); time.sleep(0.03)
    u.mouse_event(0x0002,0,0,0,0); time.sleep(0.02)
    u.mouse_event(0x0004,0,0,0,0); time.sleep(0.1)

# ── MD5追踪 ─────────────────────────────────────────
def load_track():
    if os.path.exists(TRACK):
        return json.load(open(TRACK, encoding="utf-8"))
    return {"processed_source_md5": [], "source_files": {}}

def save_track(t):
    json.dump(t, open(TRACK, "w", encoding="utf-8"), indent=2, ensure_ascii=False)

# ── 改名：将所有源文件改为日期格式 ────────────────────
def rename_sources():
    files = sorted([f for f in os.listdir(SRC)
        if f.lower().endswith((".png",".jpg",".jpeg",".webp"))
        and "_副本" not in f and "已归档" not in f
        and os.path.isfile(os.path.join(SRC, f))])

    renamed = []
    track = load_track()
    idx = 1

    # Find next available index from existing date-named files
    existing = sorted([f for f in os.listdir(SRC)
        if f.startswith(TODAY) and f.endswith((".png",".jpg",".jpeg",".webp"))])
    if existing:
        idx = max(int(f.split("_")[1].split(".")[0]) for f in existing) + 1

    for fname in files:
        # Skip already date-named files
        if fname.startswith(TODAY):
            continue

        old_path = os.path.join(SRC, fname)
        new_name = f"{TODAY}_{idx:02d}.png"
        new_path = os.path.join(SRC, new_name)

        try:
            md5 = hashlib.md5(open(old_path, "rb").read()).hexdigest()
            os.rename(old_path, new_path)
            track["source_files"][new_name] = {"md5": md5, "original": fname}
            renamed.append((fname, new_name))
            idx += 1
        except Exception as e:
            print(f"  Rename FAIL {fname}: {e}")

    if renamed:
        save_track(track)
        for old, new in renamed:
            print(f"  {old} -> {new}")

    return len(renamed)

# ── 归档已处理源图到归档文件夹 ───────────────────────
def archive_processed():
    track = load_track()
    os.makedirs(DST_ARCHIVE, exist_ok=True)

    src_files = [f for f in os.listdir(SRC)
        if f.lower().endswith((".png",".jpg",".jpeg",".webp"))
        and "_副本" not in f and "已归档" not in f
        and os.path.isfile(os.path.join(SRC, f))]

    moved = 0
    for fname in src_files:
        src_path = os.path.join(SRC, fname)
        md5 = hashlib.md5(open(src_path, "rb").read()).hexdigest()
        if md5 in track.get("processed_source_md5", []):
            dst_path = os.path.join(DST_ARCHIVE, fname)
            if not os.path.exists(dst_path):
                shutil.move(src_path, dst_path)
                moved += 1
    if moved:
        print(f"  Archived {moved} processed files")

# ── 检测新图片（未处理的源文件）────────────────────────
def get_new_images():
    track = load_track()
    processed_md5s = set(track.get("processed_source_md5", []))

    files = sorted([f for f in os.listdir(SRC)
        if f.lower().endswith((".png",".jpg",".jpeg",".webp"))
        and "_副本" not in f and "已归档" not in f
        and os.path.isfile(os.path.join(SRC, f))])

    new_files = []
    for fname in files:
        src_path = os.path.join(SRC, fname)
        md5 = hashlib.md5(open(src_path, "rb").read()).hexdigest()
        if md5 not in processed_md5s:
            new_files.append((fname, md5, src_path))

    return new_files

# ── 保存后归档 ──────────────────────────────────────
import shutil

def after_save(fname, md5):
    track = load_track()
    if "processed_source_md5" not in track:
        track["processed_source_md5"] = []
    if md5 not in track["processed_source_md5"]:
        track["processed_source_md5"].append(md5)
    save_track(track)

    # Move source to archive
    os.makedirs(DST_ARCHIVE, exist_ok=True)
    src_path = os.path.join(SRC, fname)
    dst_path = os.path.join(DST_ARCHIVE, fname)
    try:
        shutil.move(src_path, dst_path)
        print(f"  Archived source: {fname}", flush=True)
    except Exception as e:
        print(f"  Archive FAIL: {e}", flush=True)

# ── 等待窗口就绪 ────────────────────────────────────
def wait_enabled(h, ref_time=None, timeout=30):
    if ref_time is not None:
        # 后续图不能只等首图+0.2；实测会在去背未完成时 Ctrl+S，导致保存弹窗没出现/0x0。
        wait = max(ref_time + 1.0, 3.0)
        print(f"  Wait {wait:.1f}s", flush=True)
        time.sleep(wait)
        return ref_time
    t0 = time.time()
    was_disabled = False
    while time.time() - t0 < timeout:
        en = u.IsWindowEnabled(h) != 0
        if not en: was_disabled = True
        if en and was_disabled:
            elapsed = time.time() - t0
            print(f"  Ready({elapsed:.1f}s)", flush=True)
            time.sleep(0.8)
            return elapsed
        if en and not was_disabled and time.time() - t0 > 3.0:
            print(f"  Fallback 3.0s", flush=True)
            time.sleep(0.8)
            return 3.0
        time.sleep(0.05)
    return 3.0

# ── 保存流程 ────────────────────────────────────────
def do_save():
    h = fm()
    if not h:
        print("    [FAIL] Meitu window not found before save", flush=True)
        return False
    restore(h); focus(h)

    # Ctrl+S 后必须确认保存弹窗出现；否则不要继续点路径/AI变清晰/保存按钮。
    sv = None
    for attempt in range(2):
        ks()
        sv = wait_save_dialog(timeout=6)
        if sv:
            break
        print(f"    [WARN] Ctrl+S did not open save dialog, retry {attempt+1}/2", flush=True)
        h = fm()
        if h:
            restore(h); focus(h)

    if not sv:
        print("    [FAIL] Save dialog not opened; skip mouse clicks", flush=True)
        return False

    # 保存弹窗出现后再执行保存相关点击；坐标由 ck() 按当前窗口 rect 换算。
    h = fm() or sv
    ck(h, "save_path"); time.sleep(0.2); ps(DST_SAVE); time.sleep(0.2)
    ck(h, "AI_enhance"); time.sleep(0.2)
    ck(h, "save_button"); time.sleep(6)
    return True

def verify(fname):
    base = os.path.splitext(fname)[0]
    out = os.path.join(DST_SAVE, base+"_副本.png")
    for _ in range(30):
        if os.path.exists(out) and os.path.getsize(out) > 100*1024:
            try:
                img = Image.open(out); img.load(); w, h = img.size; img.close()
                return w, h, w >= MIN_W and h >= MIN_H
            except Exception:
                pass
        time.sleep(0.5)
    return 0, 0, False

# ── 归档到DS文件夹 ──────────────────────────────────
def wait_file_released(path, timeout=20):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            with open(path, "rb+"):
                return True
        except OSError as e:
            last = e
            time.sleep(0.4)
    if last:
        raise last
    return False

def retry_rename(src, dst, timeout=20):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            os.rename(src, dst)
            return True
        except OSError as e:
            last = e
            time.sleep(0.4)
    raise last

def retry_move(src, dst, timeout=20):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        try:
            shutil.move(src, dst)
            return True
        except OSError as e:
            last = e
            time.sleep(0.4)
    raise last

def archive_to_ds(single_file=None):
    if single_file:
        files = [single_file]
    else:
        files = sorted([f for f in os.listdir(DST_SAVE) if f.endswith("_副本.png")],
                       key=lambda f: os.path.getmtime(os.path.join(DST_SAVE, f)))
    if not files: return

    existing = [d for d in os.listdir(DST_OAI) if d.startswith("DS") and os.path.isdir(os.path.join(DST_OAI, d))]
    next_num = 1
    if existing:
        nums = [int(d.replace("DS","")) for d in existing if d.replace("DS","").isdigit()]
        if nums: next_num = max(nums) + 1

    for i, fname in enumerate(files):
        stem = os.path.splitext(fname.replace("_副本.png",""))[0]
        # Try to get source name from track to preserve original sort order
        new_name = f"{TODAY}-{next_num+i:04d}.png"
        folder = f"DS{next_num+i:04d}"
        folder_path = os.path.join(DST_OAI, folder)
        os.makedirs(folder_path, exist_ok=True)
        src_path = os.path.join(DST_SAVE, fname)
        renamed_path = os.path.join(DST_SAVE, new_name)
        final_path = os.path.join(folder_path, new_name)
        wait_file_released(src_path)
        retry_rename(src_path, renamed_path)
        wait_file_released(renamed_path)
        retry_move(renamed_path, final_path)
        print(f"  -> {folder}/{new_name}", flush=True)

# ══════════════════════════════════════════════════
# 主流程
# ══════════════════════════════════════════════════
def main():
    print(f"Meitu v3.0 | {TODAY}", flush=True)
    print(f"{'='*40}", flush=True)

    # Step 1: Rename sources to date format
    print("[1/5] Rename sources...", flush=True)
    n_renamed = rename_sources()
    print(f"  Renamed: {n_renamed}", flush=True)

    # Step 2: Archive already processed sources
    print("[2/5] Archive processed sources...", flush=True)
    archive_processed()

    # Step 3: Find new images
    print("[3/5] Scan new images...", flush=True)
    new_images = get_new_images()
    print(f"  New: {len(new_images)}", flush=True)

    if not new_images:
        print("[4/5] No new images to process", flush=True)
    else:
        print(f"[4/5] Process {len(new_images)} images...", flush=True)
        first = True
        ref_unlock = None
        ok = 0

        for fname, md5, img_path in new_images:
            print(f"\n  [{ok+1}/{len(new_images)}] {fname}", flush=True)

            if first:
                subprocess.run(["taskkill","/F","/IM","XiuXiu.exe"],capture_output=True,timeout=5)
                time.sleep(2)
                subprocess.Popen([EXE, img_path]); time.sleep(5)
                h = fm()
                restore(h)
                u.SetWindowPos(h, 0, 1280, 0, 1280, 1440, 0x0040); time.sleep(0.3)
                focus(h)
                ck(h, "AI_tools"); time.sleep(0.5)
                ck(h, "smart_cutout")
                ref_unlock = wait_enabled(h)
                if not do_save():
                    print("    [FAIL] Save aborted", flush=True)
                    first = False
                    continue
                first = False
            else:
                h = fm(); restore(h); focus(h); kw(); time.sleep(1)
                ck(h, "dont_save"); time.sleep(0.5)
                subprocess.Popen([EXE, img_path]); time.sleep(3)
                h = fm(); restore(h); focus(h)
                wait_enabled(h, ref_time=ref_unlock)
                if not do_save():
                    print("    [FAIL] Save aborted", flush=True)
                    continue

            w, hh, ok_size = verify(fname)
            if ok_size:
                print(f"    [OK] {w}x{hh}", flush=True)
                ok += 1
                after_save(fname, md5)
                archive_to_ds(single_file=os.path.basename(img_path).replace(".png","") + "_副本.png")
            else:
                print(f"    [FAIL] {w}x{hh}", flush=True)

        subprocess.run(["taskkill","/F","/IM","XiuXiu.exe"],capture_output=True,timeout=5)

    # Step 5: Clear temp files
    print("[5/5] Clean up...", flush=True)
    for f in os.listdir(DST_SAVE):
        try: os.remove(os.path.join(DST_SAVE, f))
        except: pass
    print(f"  Temp folder cleared", flush=True)

    print(f"\nDone", flush=True)

if __name__ == "__main__":
    main()