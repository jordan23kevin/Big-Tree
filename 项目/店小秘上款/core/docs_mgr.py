"""docs_mgr.py - AGENTS / SKILL 文档自动化管理系统

核心能力：
1. 版本号管理（vYYYYMMDD_N 自动递增）
2. 历史版本存档（永不覆盖）
3. 自动回滚至任意版本
4. 规则优先级控制
5. 版本元数据追踪

架构：
docs_mgr.py
  ├─ agents/AGENTS.md          ← 当前生效版本
  ├─ skills/SKILL.md           ← 当前生效版本
  ├─ assets/versions/agents/   ← AGENTS 历史版本存档
  │   ├─ v20260604_01.md
  │   ├─ v20260604_02.md
  │   └─ meta.json             ← 版本元数据
  └─ assets/versions/skills/   ← SKILL 历史版本存档
      ├─ v20260604_01.md
      ├─ v20260604_02.md
      └─ meta.json             ← 版本元数据
"""

import os
import json
import re
import shutil
from datetime import datetime
from typing import Optional, List


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AGENTS_PATH = os.path.join(BASE_DIR, "agents", "AGENTS.md")
SKILLS_PATH = os.path.join(BASE_DIR, "skills", "SKILL.md")
VERSIONS_DIR = os.path.join(BASE_DIR, "assets", "versions")
AGENTS_VERSIONS_DIR = os.path.join(VERSIONS_DIR, "agents")
SKILLS_VERSIONS_DIR = os.path.join(VERSIONS_DIR, "skills")


# ===================== 版本号生成 =====================

def generate_version() -> str:
    """生成版本号：vYYYYMMDD_N（当天第N次）。

    如 v20260604_01, v20260604_02, ...
    """
    today = datetime.now().strftime("%Y%m%d")
    prefix = f"v{today}_"

    # 扫描两类版本目录，找出当天最大序号
    max_n = 0
    for d in [AGENTS_VERSIONS_DIR, SKILLS_VERSIONS_DIR]:
        if not os.path.exists(d):
            continue
        for f in os.listdir(d):
            if f.endswith(".md") and f.startswith(prefix):
                try:
                    n = int(f.replace(prefix, "").replace(".md", ""))
                    max_n = max(max_n, n)
                except ValueError:
                    continue

    return f"{prefix}{max_n + 1:02d}"


def parse_version(version_str: str) -> Optional[dict]:
    """解析版本号为结构化数据。"""
    m = re.match(r"^v(\d{8})_(\d{2})$", version_str)
    if m:
        return {"date": m.group(1), "seq": int(m.group(2)), "version": version_str}
    return None


# ===================== 文档内容管理 =====================

def _read_file(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def _write_file(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def _get_header_block(doc_type: str, version: str, priority: int = 0) -> str:
    """生成文档头信息块。"""
    lines = [
        f"# Version: {version}",
        f"# Type: {doc_type}",
        f"# Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"# Priority: {priority}",
        ""
    ]
    return "\n".join(lines)


def _strip_header(content: str) -> str:
    """移除文档头部元数据块，返回纯内容。

    规则：
    - 删除文档开头的所有 # Version / # Type / # Generated / # Priority 行
    - 保留第一个非元数据行（如 ## 章节标题）
    - 空行也保留
    """
    lines = content.split("\n")
    header_keys = {"# Version:", "# Type:", "# Generated:", "# Priority:"}
    body_start = 0
    for i, line in enumerate(lines):
        s = line.strip()
        # 跳过元数据行和它们之间的空行
        if any(s.startswith(k) for k in header_keys):
            continue
        if not s:
            continue
        # 到达正文
        body_start = i
        break
    return "\n".join(lines[body_start:]).strip()


def _extract_version(content: str) -> Optional[str]:
    """从文档内容中提取版本号。"""
    for line in content.split("\n"):
        if line.startswith("# Version:"):
            return line.split(":", 1)[1].strip()
    return None


# ===================== 保存当前版本（存档 + 更新） =====================

def save_agents(content: str, priority: int = 0, author: str = "system") -> str:
    """保存 AGENTS.md（存档旧版 + 写入新版）。

    流程：
    1. 生成版本号
    2. 读取当前内容（如有）存档到 versions/
    3. 写入新内容到 AGENTS.md（带版本头）

    Args:
        content: AGENTS.md 新内容
        priority: 规则优先级（数字越大优先级越高）
        author: 修改者标识

    Returns:
        新版本号
    """
    return _save_doc("agents", AGENTS_PATH, AGENTS_VERSIONS_DIR, content, priority, author)


def save_skills(content: str, priority: int = 0, author: str = "system") -> str:
    """保存 SKILL.md。"""
    return _save_doc("skills", SKILLS_PATH, SKILLS_VERSIONS_DIR, content, priority, author)


def _save_doc(doc_type: str, live_path: str, versions_dir: str,
              content: str, priority: int, author: str) -> str:
    version = generate_version()

    # 1. 如果当前文件存在，先存档旧版
    if os.path.exists(live_path):
        old_content = _read_file(live_path)
        old_version = _extract_version(old_content) or "unknown"
        archive_path = os.path.join(versions_dir, f"{old_version}.md")
        if not os.path.exists(archive_path):
            _write_file(archive_path, old_content)
            _add_to_meta(versions_dir, old_version, doc_type, "archived", priority, author)

    # 2. 写入新内容（带版本头）
    header = _get_header_block(doc_type, version, priority)
    full_content = header + content.strip()
    _write_file(live_path, full_content)

    # 3. 同时存档新版本
    archive_path = os.path.join(versions_dir, f"{version}.md")
    _write_file(archive_path, full_content)
    _add_to_meta(versions_dir, version, doc_type, "current", priority, author)

    return version


# ===================== 版本元数据 =====================

META_FILE = "meta.json"


def _meta_path(versions_dir: str) -> str:
    return os.path.join(versions_dir, META_FILE)


def _load_meta(versions_dir: str) -> list:
    path = _meta_path(versions_dir)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return []


def _save_meta(versions_dir: str, meta: list) -> None:
    with open(_meta_path(versions_dir), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)


def _add_to_meta(versions_dir: str, version: str, doc_type: str,
                 status: str, priority: int, author: str) -> None:
    meta = _load_meta(versions_dir)
    new_entry = {
        "version": version,
        "type": doc_type,
        "status": status,
        "priority": priority,
        "author": author,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    # 如果版本已存在，更新状态
    for i, entry in enumerate(meta):
        if entry["version"] == version:
            meta[i] = new_entry
            break
    else:
        meta.append(new_entry)
    _save_meta(versions_dir, meta)


# ===================== 版本查询 =====================

def list_agents_versions() -> List[dict]:
    """列出 AGENTS.md 所有版本。"""
    return _list_versions(AGENTS_VERSIONS_DIR)


def list_skills_versions() -> List[dict]:
    """列出 SKILL.md 所有版本。"""
    return _list_versions(SKILLS_VERSIONS_DIR)


def _list_versions(versions_dir: str) -> List[dict]:
    meta = _load_meta(versions_dir)

    # 确保与磁盘实际文件同步
    existing = set()
    if os.path.exists(versions_dir):
        for f in os.listdir(versions_dir):
            if f.endswith(".md") and f != META_FILE:
                existing.add(f.replace(".md", ""))

    result = [e for e in meta if e["version"] in existing]
    result.sort(key=lambda x: x["version"], reverse=True)
    return result


def get_agents_version(version: str) -> Optional[str]:
    """获取指定版本的 AGENTS.md 内容。"""
    return _get_version(AGENTS_VERSIONS_DIR, version)


def get_skills_version(version: str) -> Optional[str]:
    """获取指定版本的 SKILL.md 内容。"""
    return _get_version(SKILLS_VERSIONS_DIR, version)


def _get_version(versions_dir: str, version: str) -> Optional[str]:
    path = os.path.join(versions_dir, f"{version}.md")
    if os.path.exists(path):
        return _read_file(path)
    return None


def get_latest_agents_version() -> Optional[str]:
    """获取最新 AGENTS 版本号。"""
    versions = list_agents_versions()
    return versions[0]["version"] if versions else None


def get_latest_skills_version() -> Optional[str]:
    """获取最新 SKILL 版本号。"""
    versions = list_skills_versions()
    return versions[0]["version"] if versions else None


# ===================== 回滚 =====================

def rollback_agents(version: str) -> bool:
    """回滚 AGENTS.md 到指定版本。

    回滚操作本身也会产生一个新的版本记录。
    """
    return _rollback("agents", AGENTS_PATH, AGENTS_VERSIONS_DIR, version)


def rollback_skills(version: str) -> bool:
    """回滚 SKILL.md 到指定版本。"""
    return _rollback("skills", SKILLS_PATH, SKILLS_VERSIONS_DIR, version)


def _rollback(doc_type: str, live_path: str, versions_dir: str, target_version: str) -> bool:
    content = _get_version(versions_dir, target_version)
    if not content:
        return False

    # 提取优先级
    priority = 0
    for line in content.split("\n"):
        if line.startswith("# Priority:"):
            try:
                priority = int(line.split(":", 1)[1].strip())
            except:
                pass

    # 提取纯内容（不含版本头）
    pure_content = _strip_header(content)
    # 存档当前版本，然后写回目标版本内容
    version = _save_doc(doc_type, live_path, versions_dir, pure_content, priority, f"rollback_from_{target_version}")

    # 在 meta 中标记被回滚的版本
    meta = _load_meta(versions_dir)
    for entry in meta:
        if entry["version"] == target_version:
            entry["restored_at"] = datetime.now().isoformat()
    _save_meta(versions_dir, meta)

    return True


# ===================== 规则优先级系统 =====================

def apply_priority_rule(doc_type: str, section_name: str, rule_content: str, priority: int) -> str:
    """按优先级应用规则。

    高优先级（数字大）的规则会覆盖低优先级（数字小）的规则。
    如果同优先级，追加到文档末尾。

    Args:
        doc_type: "agents" 或 "skills"
        section_name: 章节名称（如 "执行规则"）
        rule_content: 规则内容
        priority: 优先级（数字越大越高）

    Returns:
        新版本号
    """
    path = AGENTS_PATH if doc_type == "agents" else SKILLS_PATH
    versions_dir = AGENTS_VERSIONS_DIR if doc_type == "agents" else SKILLS_VERSIONS_DIR

    if os.path.exists(path):
        current = _read_file(path)
    else:
        current = ""

    pure = _strip_header(current)
    current_priority = 0
    for line in current.split("\n"):
        if line.startswith("# Priority:"):
            try:
                current_priority = int(line.split(":", 1)[1].strip())
            except:
                pass

    # 规则：高优先级覆盖低优先级
    if priority < current_priority and pure:
        # 当前优先级更高，不覆盖
        return _extract_version(current) or "no_change"

    # 构建新内容
    section_header = f"\n\n## {section_name}\n\n"
    if section_name in pure:
        # 替换已有章节（按优先级覆盖）
        lines = pure.split("\n")
        new_lines = []
        in_section = False
        for line in lines:
            if line.strip().startswith(f"## {section_name}"):
                in_section = True
                new_lines.append(section_header.strip())
                new_lines.append(rule_content.strip())
                continue
            if in_section and line.strip().startswith("## "):
                in_section = False
                new_lines.append(line)
                continue
            if not in_section:
                new_lines.append(line)
        new_content = "\n".join(new_lines)
    else:
        # 追加到末尾
        new_content = pure + section_header + rule_content.strip()

    return _save_doc(doc_type, path, versions_dir, new_content, priority, f"priority_{priority}")


def compare_versions(doc_type: str, v1: str, v2: str) -> dict:
    """对比两个版本的差异。

    Returns:
        {"v1": str, "v2": str, "same": bool, "v1_lines": int, "v2_lines": int}
    """
    c1 = _get_version(AGENTS_VERSIONS_DIR if doc_type == "agents" else SKILLS_VERSIONS_DIR, v1)
    c2 = _get_version(AGENTS_VERSIONS_DIR if doc_type == "agents" else SKILLS_VERSIONS_DIR, v2)

    result = {
        "v1": v1,
        "v2": v2,
        "same": c1 == c2 if c1 and c2 else False,
        "v1_lines": len(c1.split("\n")) if c1 else 0,
        "v2_lines": len(c2.split("\n")) if c2 else 0,
        "v1_exists": c1 is not None,
        "v2_exists": c2 is not None,
    }
    return result


# ===================== 初始化（首次运行建立基线） =====================

def init_agents(content: str = None, priority: int = 0) -> str:
    """初始化 AGENTS.md（首次建立基线版本）。

    如果已存在则不覆盖。
    """
    if os.path.exists(AGENTS_PATH):
        # 如果尚未有版本记录，从现有文件创建基线
        meta = _load_meta(AGENTS_VERSIONS_DIR)
        if not meta:
            existing = _read_file(AGENTS_PATH)
            version = f"v{datetime.now().strftime('%Y%m%d')}_00"
            archive_path = os.path.join(AGENTS_VERSIONS_DIR, f"{version}.md")
            _write_file(archive_path, existing)
            _add_to_meta(AGENTS_VERSIONS_DIR, version, "agents", "baseline", priority, "init")
            # 添加版本头
            header = _get_header_block("agents", version, priority)
            _write_file(AGENTS_PATH, header + existing.strip())
            return version
        return get_latest_agents_version() or "exists"

    version = generate_version()
    c = content or "# AGENTS.md\n\n系统规则文档。\n"
    header = _get_header_block("agents", version, priority)
    full = header + c.strip()
    _write_file(AGENTS_PATH, full)
    archive_path = os.path.join(AGENTS_VERSIONS_DIR, f"{version}.md")
    _write_file(archive_path, full)
    _add_to_meta(AGENTS_VERSIONS_DIR, version, "agents", "current", priority, "init")
    return version


def init_skills(content: str = None, priority: int = 0) -> str:
    """初始化 SKILL.md。"""
    if os.path.exists(SKILLS_PATH):
        meta = _load_meta(SKILLS_VERSIONS_DIR)
        if not meta:
            existing = _read_file(SKILLS_PATH)
            version = f"v{datetime.now().strftime('%Y%m%d')}_00"
            archive_path = os.path.join(SKILLS_VERSIONS_DIR, f"{version}.md")
            _write_file(archive_path, existing)
            _add_to_meta(SKILLS_VERSIONS_DIR, version, "skills", "baseline", priority, "init")
            header = _get_header_block("skills", version, priority)
            _write_file(SKILLS_PATH, header + existing.strip())
            return version
        return get_latest_skills_version() or "exists"

    version = generate_version()
    c = content or "# SKILL.md\n\n技能说明文档。\n"
    header = _get_header_block("skills", version, priority)
    full = header + c.strip()
    _write_file(SKILLS_PATH, full)
    archive_path = os.path.join(SKILLS_VERSIONS_DIR, f"{version}.md")
    _write_file(archive_path, full)
    _add_to_meta(SKILLS_VERSIONS_DIR, version, "skills", "current", priority, "init")
    return version


# ===================== 工具 =====================

def get_current_agents_version() -> Optional[str]:
    """获取当前 AGENTS.md 版本号。"""
    if not os.path.exists(AGENTS_PATH):
        return None
    return _extract_version(_read_file(AGENTS_PATH))


def get_current_skills_version() -> Optional[str]:
    """获取当前 SKILL.md 版本号。"""
    if not os.path.exists(SKILLS_PATH):
        return None
    return _extract_version(_read_file(SKILLS_PATH))


def get_agents_history() -> List[dict]:
    """获取完整版本历史（含元数据）。"""
    versions = list_agents_versions()
    meta = {e["version"]: e for e in _load_meta(AGENTS_VERSIONS_DIR)}
    result = []
    for v in versions:
        info = meta.get(v["version"], {})
        result.append({**v, **info})
    return result


def get_skills_history() -> List[dict]:
    """获取完整版本历史。"""
    versions = list_skills_versions()
    meta = {e["version"]: e for e in _load_meta(SKILLS_VERSIONS_DIR)}
    result = []
    for v in versions:
        info = meta.get(v["version"], {})
        result.append({**v, **info})
    return result
