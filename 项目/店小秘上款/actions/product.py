"""product.py - DS SKU 处理模块 v3.0

职责：
- 扫描 D:\Semems\0AI 合法 SKU 目录
- title.md 读写（兼容两种格式）
- 标题缓存管理（JSON + MD 双缓存）
- 不包含流程逻辑
"""

import os
import re
import json
import logging
from datetime import datetime
from typing import List, Optional, Tuple

SKU_ROOT = r"D:\Semems\0AI"
SKU_PATTERN = re.compile(r"^DS\d{4}$")
CACHE_FILE = os.path.join(SKU_ROOT, "标题缓存.json")

LOG_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "logs")
LOG_FILE = os.path.join(LOG_DIR, "workflow.log")


def _get_logger():
    logger = logging.getLogger("product")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    os.makedirs(LOG_DIR, exist_ok=True)
    fh = logging.FileHandler(LOG_FILE, encoding="utf-8")
    fh.setLevel(logging.INFO)
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(fh)
    return logger


def cw(s: str) -> int:
    """字符宽度：中文=2，其他=1"""
    return sum(2 if "\u4e00" <= c <= "\u9fff" else 1 for c in s)


def _load_cache() -> dict:
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}


def _save_cache(cache: dict) -> None:
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def get_cached_title(sku: str) -> Tuple[Optional[str], Optional[str]]:
    """读取缓存标题，返回 (cn, en)。

    读取顺序：JSON缓存 → title.md（兼容 #标题 和 #中文标题 两种格式）
    任意字段缺失返回 None，异常返回 (None, None)
    """
    logger = _get_logger()
    cn, en = None, None

    # 1. JSON 缓存
    cache = _load_cache()
    if sku in cache:
        entry = cache[sku]
        cn = entry.get("cn") or None
        en = entry.get("en") or None
        if cn:
            logger.info(f"[cache] JSON hit: {sku}")
            return cn, en

    # 2. title.md
    md_path = os.path.join(SKU_ROOT, sku, "title.md")
    if not os.path.exists(md_path):
        return None, None

    try:
        with open(md_path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception:
        logger.warning(f"[cache] read error: {sku}")
        return None, None

    # 格式A：# 标题
    m = re.search(r"# \u6807\u9898\n\n(.+?)(?:\n\n# |\Z)", content, re.DOTALL)
    if m:
        cn = m.group(1).strip().split("\n")[0] or None

    # 格式B：# 中文标题
    m2 = re.search(r"# \u4e2d\u6587\u6807\u9898\n\n(.+?)(?:\n\n# |\Z)", content, re.DOTALL)
    if m2:
        cn = m2.group(1).strip().split("\n")[0] or None

    # 英文标题
    m3 = re.search(r"# \u82f1\u6587\u6807\u9898\n\n(.+?)(?:\n\n# |\Z)", content, re.DOTALL)
    if m3:
        en = m3.group(1).strip().split("\n")[0] or None

    logger.info(f"[cache] title.md: {sku} cn={'Y' if cn else 'N'} en={'Y' if en else 'N'}")
    return cn, en



def trim_title(title: str, sku: str, max_width=200):
    """Trim title by width (cw): cut at last comma within limit, keep SKU at end.

    Args:
        title: Product title (may or may not end with SKU).
        sku: The SKU string to append at the end.
        max_width: Max width (Chinese=2, ASCII=1).
    Returns:
        Trimmed title ending with SKU, width <= max_width.
    """
    if not title:
        return ""
    title = title.strip()
    if not title.endswith(sku):
        title = f"{title} {sku}"
    if cw(title) <= max_width:
        return title
    sku_overhead = 1 + len(sku)
    body_max = max_width - sku_overhead
    body = title[:-(sku_overhead)].rstrip()
    r2, w, last_comma_pos = "", 0, -1
    for c in body:
        n = 2 if "\u4e00" <= c <= "\u9fff" else 1
        if w + n > body_max:
            break
        r2 += c
        w += n
        if c in ("\uff0c", ","):
            last_comma_pos = len(r2)
    if last_comma_pos > 0:
        r2 = r2[:last_comma_pos].rstrip("\uff0c,")
    result = f"{r2.rstrip()} {sku}"
    if cw(result) > max_width:
        # Hard truncate by width as last resort
        r3, w2 = "", 0
        for c in body:
            n = 2 if "\u4e00" <= c <= "\u9fff" else 1
            if w2 + n > body_max:
                break
            r3 += c
            w2 += n
        result = f"{r3.rstrip()} {sku}"
    return result
def save_titles(sku: str, cn: str, en: str) -> Tuple[str, str]:
    """Truncate with trim_title, then cache to title.md + JSON."""
    logger = _get_logger()
    cn = cn.strip()
    en = en.strip()

    ecn, een = get_cached_title(sku)
    if ecn and een:
        logger.info(f"[save] skip: {sku} already cached")
        return ecn, een

    # 直接使用豆包生成的标题，不重新编辑
    cn = cn.strip()
    en = en.strip()

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    md = (
        f"# SKU\n\n{sku}\n\n"
        f"# \u4e2d\u6587\u6807\u9898\n\n{cn}\n\n"
        f"# \u82f1\u6587\u6807\u9898\n\n{en}\n\n"
        f"# \u72b6\u6001\n\ngenerated\n\n"
        f"# \u521b\u5efa\u65f6\u95f4\n\n{now}\n"
    )
    md_path = os.path.join(SKU_ROOT, sku, "title.md")
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md)

    cache = _load_cache()
    cache[sku] = {"cn": cn, "en": en, "time": now}
    _save_cache(cache)

    logger.info(f"[save] done: {sku} cn={len(cn)} en={len(en)}")
    return cn, en
def get_tshirt_images(sku_path: str) -> list:
    """获取 T 恤主体图（排除印花素材图）。

    识别规则：
    - T恤图：文件名含 白正/白背/黑正/黑背/主图/model/front/tee/T恤
    - 印花图：含 贴图/印花/pattern/design/png 或 .png 扩展名
    """
    tshirt_kw = ["白正", "白背", "黑正", "黑背", "主图", "model", "front", "tee", "T恤"]
    design_kw = ["贴图", "印花", "pattern", "design"]

    all_files = os.listdir(sku_path)
    tshirt_images = []
    design_images = []

    for f in all_files:
        fpath = os.path.join(sku_path, f)
        if not os.path.isfile(fpath):
            continue
        ext = os.path.splitext(f)[1].lower()
        if ext not in {".png", ".jpg", ".jpeg", ".webp"}:
            continue

        name = f.lower()

        # PNG 文件直接归为印花
        if ext == ".png":
            design_images.append(fpath)
            continue

        # 检查是否包含设计关键词
        is_design = any(kw in name for kw in design_kw)

        # 检查是否包含 T 恤关键词
        is_tshirt = any(kw in name for kw in tshirt_kw)

        if is_tshirt and not is_design:
            tshirt_images.append(fpath)
        elif is_design and not is_tshirt:
            design_images.append(fpath)
        else:
            # JPG 且无明确关键词，按大小判断（大文件更可能是照片）
            size = os.path.getsize(fpath)
            if size > 500 * 1024:  # > 500KB
                tshirt_images.append(fpath)
            else:
                design_images.append(fpath)

    return sorted(tshirt_images), sorted(design_images)


def get_color_images(sku_path: str) -> dict:
    """从 SKU 目录文件名解析颜色，返回 {颜色: [图片路径]}。"""
    import os as _os
    tshirt_kw = ["白正", "白背", "黑正", "黑背", "主图", "model", "front", "tee", "T恤"]
    result = {}
    for f in _os.listdir(sku_path):
        fpath = _os.path.join(sku_path, f)
        if not _os.path.isfile(fpath): continue
        ext = _os.path.splitext(f)[1].lower()
        if ext not in {".png", ".jpg", ".jpeg", ".webp"}: continue
        if ext == ".png": continue  # skip design images
        name = f.lower()
        is_tshirt = any(kw.lower() in name for kw in tshirt_kw)
        if not is_tshirt: continue
        # Detect color from filename
        color = "白色"  # default white
        if "黑" in name or "black" in name: color = "黑色"
        if "红" in name or "red" in name: color = "红色"
        if "蓝" in name or "blue" in name: color = "蓝色"
        if "绿" in name or "green" in name: color = "绿色"
        if "黄" in name or "yellow" in name: color = "黄色"
        if "灰" in name or "gray" in name or "grey" in name: color = "灰色"
        if "粉" in name or "pink" in name: color = "粉色"
        if "紫" in name or "purple" in name: color = "紫色"
        if color not in result: result[color] = []
        result[color].append(fpath)
    if not result:
        # fallback: all tshirt images go to white
        for f in _os.listdir(sku_path):
            fpath = _os.path.join(sku_path, f)
            if not _os.path.isfile(fpath): continue
            ext = _os.path.splitext(f)[1].lower()
            if ext not in {".jpg", ".jpeg", ".webp"}: continue
            if any(kw.lower() in f.lower() for kw in ["贴", "印", "pattern", "design"]): continue
            result["白色"] = [fpath]
    return result
def scan_skus() -> List[dict]:
    """扫描合法 SKU 目录。"""
    result = []
    if not os.path.exists(SKU_ROOT):
        return result
    for entry in sorted(os.listdir(SKU_ROOT)):
        path = os.path.join(SKU_ROOT, entry)
        if not os.path.isdir(path) or not SKU_PATTERN.match(entry):
            continue
        tshirt_imgs, _ = get_tshirt_images(path)
        images = tshirt_imgs
        if not images:
            continue
        cn, en = get_cached_title(entry)
        result.append({
            "sku": entry,
            "path": path,
            "images": images,
            "has_title": cn is not None,
            "title_data": {"cn": cn, "en": en} if cn else None,
            "title_status": "GENERATED" if cn else "MISSING"
        })
    return result


def count_skus() -> dict:
    all_skus = scan_skus()
    g = sum(1 for s in all_skus if s["has_title"])
    return {"total": len(all_skus), "generated": g, "pending": len(all_skus) - g}


def get_next_pending() -> Optional[dict]:
    for s in scan_skus():
        if not s["has_title"]:
            return s
    return None


def validate_sku(sku: str) -> bool:
    return bool(SKU_PATTERN.match(sku))


def title_exists(sku: str) -> bool:
    cn, _ = get_cached_title(sku)
    return cn is not None


def read_title(sku: str) -> Optional[dict]:
    cn, en = get_cached_title(sku)
    if cn is None:
        return None
    return {"sku": sku, "title": cn, "en_title": en or "", "status": "generated"}


def get_title_text(sku: str) -> Optional[str]:
    cn, _ = get_cached_title(sku)
    return cn


def write_title(sku: str, title: str, status: str = "generated") -> str:
    save_titles(sku, title, "")
    return os.path.join(SKU_ROOT, sku, "title.md")
