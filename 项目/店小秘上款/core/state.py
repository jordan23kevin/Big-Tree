"""state.py - DS SKU 状态管理（幂等支持）

记录每个 SKU 的各步骤完成状态。
"""
import json, os
from datetime import datetime

STATE_FILE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "assets", "state.json")


def _load():
    if not os.path.exists(STATE_FILE):
        return {"skus": {}}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {"skus": {}}


def _save(data):
    os.makedirs(os.path.dirname(STATE_FILE), exist_ok=True)
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def get_sku_state(sku: str) -> dict:
    """获取 SKU 的完整状态。"""
    data = _load()
    return data.get("skus", {}).get(sku, {"steps": {}, "status": "pending"})


def set_sku_state(sku: str, status: str):
    """设置 SKU 整体状态。"""
    data = _load()
    data.setdefault("skus", {}).setdefault(sku, {"steps": {}})
    data["skus"][sku]["status"] = status
    data["skus"][sku]["updated_at"] = datetime.now().isoformat()
    _save(data)


def is_step_done(sku: str, step: str) -> bool:
    """检查 SKU 的某步骤是否已完成。"""
    state = get_sku_state(sku)
    return state.get("steps", {}).get(step) == "done"


def mark_step_done(sku: str, step: str):
    """标记 SKU 的某步骤为完成。"""
    data = _load()
    data.setdefault("skus", {}).setdefault(sku, {"steps": {}})
    data["skus"][sku]["steps"][step] = "done"
    data["skus"][sku]["updated_at"] = datetime.now().isoformat()
    _save(data)


def get_pending_steps(sku: str) -> list:
    """获取 SKU 未完成的步骤列表。"""
    from core.workflow import STEPS
    state = get_sku_state(sku)
    done = state.get("steps", {})
    return [s for s in STEPS if done.get(s) != "done"]


def reset_sku(sku: str):
    """重置 SKU 状态（用于重新处理）。"""
    data = _load()
    if sku in data.get("skus", {}):
        data["skus"][sku]["steps"] = {}
        data["skus"][sku]["status"] = "pending"
        _save(data)
