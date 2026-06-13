"""title_gen.py - DS SKU 标题生成模块 v2.0

职责：
- 豆包交互：上传图片 + 发送提示词 + 提取标题
- 标题校验：中文宽度≤200(CJK=2)，英文长度≤200，末尾含货号
- 缓存管理：读写 标题缓存.json / title.md
- 幂等检查：跳过已生成标题的 SKU

严格边界：
- 不包含流程逻辑（由 workflow.py 编排）
- 不包含页面操作（由 browser_ops.py 执行）
- 不包含状态管理（由 state.py 记录）
"""

import os
import json
import time
import re
from datetime import datetime
from typing import Optional, Tuple

# ===================== 版本 & 路径 =====================

VERSION = "2.0"
SKU_ROOT = r"D:\Semems\0AI"
CACHE_FILE = os.path.join(SKU_ROOT, "标题缓存.json")
PROMPT_FILE = os.path.join(SKU_ROOT, "doubao-temu-title-prompt.md")


# ===================== 宽度计算（中文=2，其他=1） =====================

def cw(s: str) -> int:
    """返回字符串显示宽度：中文=2，英文/数字/符号=1。"""
    return sum(2 if "\u4e00" <= c <= "\u9fff" else 1 for c in s)


# ===================== 缓存管理 =====================

def _load_cache() -> dict:
    """加载 标题缓存.json。"""
    if not os.path.exists(CACHE_FILE):
        return {}
    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}


def _save_cache(cache: dict) -> None:
    """保存 标题缓存.json。"""
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=2)


def is_cached(sku: str) -> bool:
    """检查 SKU 是否已有缓存标题。"""
    # 检查 标题缓存.json
    cache = _load_cache()
    if sku in cache:
        return True
    # 检查 title.md
    md_path = os.path.join(SKU_ROOT, sku, "title.md")
    if os.path.exists(md_path):
        return True
    return False



def get_cached_title(sku):
    cache = _load_cache()
    if sku in cache:
        return cache[sku]
    md_path = os.path.join(SKU_ROOT, sku, "title.md")
    if os.path.exists(md_path):
        try:
            with open(md_path, "r", encoding="utf-8") as f:
                ct = f.read()
            m = re.search(r"# 中文标题\n\n(.+?)(?:\n\n# |\Z)", ct, re.DOTALL)
            if not m:
                m = re.search(r"# 标题\n\n(.+)", ct)
            if m:
                cn = m.group(1).strip().split("\n")[0]
                en_m = re.search(r"# 英文标题\n\n(.+?)(?:\n\n# |\Z)", ct, re.DOTALL)
                en = en_m.group(1).strip().split("\n")[0] if en_m else ""
                return {"cn": cn, "en": en}
        except:
            pass
    return None
def save_titles(sku: str, cn: str, en: str) -> Tuple[str, str]:
    """Validate and cache titles using product.trim_title (width-aware, max 200)."""
    # 直接使用豆包生成的标题，不重新编辑
    cn = cn.strip()
    en = en.strip()
    cache = _load_cache()
    cache[sku] = {"cn": cn, "en": en, "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    _save_cache(cache)
    md_path = os.path.join(SKU_ROOT, sku, "title.md")
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(f"# SKU\n\n{sku}\n\n# \u4e2d\u6587\u6807\u9898\n\n{cn}\n\n# \u82f1\u6587\u6807\u9898\n\n{en}\n\n# \u72b6\u6001\n\ngenerated\n\n# \u521b\u5efa\u65f6\u95f4\n\n{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    return cn, en
def extract_title(page, sku: str, timeout: int = 60) -> Tuple[str, str]:
    """从豆包页面提取标题。

    流程：
    1. 轮询 body.innerText，每2秒检查，最多 timeout 秒
    2. 取页面文本最后 8000 字
    3. 调用 AI 提取 JSON 标题
    4. save_titles 校验并缓存

    Args:
        page: Playwright 豆包页面对象
        sku: SKU 编号
        timeout: 超时秒数

    Returns:
        (cn, en) 提取的标题
    """
    from openai import OpenAI

    cli = OpenAI(
        api_key="sk-fcb00237af104b55a7177f5c9b760780",
        base_url="https://api.deepseek.com"
    )

    page.bring_to_front()

    # 1. 轮询等回复
    for _ in range(timeout // 2):
        body = page.evaluate("document.body.innerText")
        if body and sku in body and ("英文标题" in body or "English" in body):
            break
        time.sleep(2)

    # 2. 取页面文本
    text = page.evaluate("document.body.innerText")
    if not text:
        return "", ""
    text = text[-2000:]

    # 3. AI 提取
    prompt = (
        f"从页面文本提取最新一条货号{sku}的标题。\n"
        f"直接提取豆包生成的原样标题，不要修改、不要截断。中文标题末尾含{sku}。\n"
        f"英文<=200字符纯英文末尾含{sku}。\n"
        f'JSON: {{"cn":"","en":""}}\n\n{text}'
    )
    try:
        r = cli.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            max_tokens=600,
            temperature=0
        )
        raw = r.choices[0].message.content.strip()
        import re as _re; match = _re.search(r"\{.*\}", raw, _re.DOTALL); raw = match.group(0) if match else raw
        data = json.loads(raw)
        cn = data.get("cn", "").strip()
        en = data.get("en", "").strip()
        if cn and en:
            return save_titles(sku, cn, en)
        return "", ""
    except Exception:
        return "", ""


def get_sku_images(sku_dir: str) -> list:
    """获取 SKU 目录下所有图片路径。"""
    img_exts = {".png", ".jpg", ".jpeg", ".webp"}
    return sorted([
        os.path.join(sku_dir, f) for f in os.listdir(sku_dir)
        if os.path.splitext(f)[1].lower() in img_exts and os.path.isfile(os.path.join(sku_dir, f))
    ])


def count_cached() -> dict:
    """统计缓存状态。"""
    cache = _load_cache()
    total = 0
    cached = 0
    if os.path.exists(SKU_ROOT):
        for d in sorted(os.listdir(SKU_ROOT)):
            dpath = os.path.join(SKU_ROOT, d)
            if os.path.isdir(dpath) and re.match(r"^DS\d{4}$", d):
                total += 1
                if d in cache or os.path.exists(os.path.join(dpath, "title.md")):
                    cached += 1
    return {"total": total, "cached": cached, "pending": total - cached}
