# Temu 核价3.0 技能手册

> 来源: `E:\Hermes\项目\核价\架构.md`

## 何时使用

以下情况加载本技能：
- Temu 核价、批量核价、调整报价
- 上新生命周期管理
- 重新调整申报价格
- `E:\Codex\script\核价3.0` 相关

## 核心流程（8步DSL）

1. **NAVIGATE_TO_PRODUCT_SELECT** — 导航到上新生命周期管理页
2. **SELECT_ALL_OPEN_DRAWER** — 切"全部"标签 → 全选 → 打开批量抽屉
3. **CHECK_PRICES** — 逐屏扫描，低于门槛价勾选（dispatchEvent）
4. **ADJUST_PRICE** — 下拉选"重新调整报价"
5. **CLICK_FILL** — 点"填写"按钮
6. **FILL_PRICES** — 填价（原价-1），SKC@site 精确匹配
7. **SUBMIT_ALL** — 全部提交
8. **CONFIRM_SUBMIT** — 确认提交

## 用法

```bash
cd E:\Codex\script\核价3.0

# 完整流程
node executor.js

# 自定义任务
$env:TASKS = "CHECK_PRICES,FILL_PRICES"
node executor.js

# 启动 Socket 监控
python monitor_server.py
```

## 核心文件

| 文件 | 说明 |
|------|------|
| executor.js | DSL调度器 + 8步流程 |
| temu_engine_v32.js | v3.7 自学习引擎 |
| dsl_tasks.json | 任务队列定义 |
| state.json | DSL断点状态 |
| monitor_server.py | Socket:9999 事件总线 |
| monitor.py / page_monitor.py | 页面变化监控 |

## 技术坑点

1. **React 合成事件**：必须用 `dispatchEvent(new MouseEvent("click"))`，不能用 `element.click()`
2. **虚拟滚动 DOM 失效**：核价+勾选必须在同一 evaluate 内完成
3. **dispatchEvent 假成功**：dispatchEvent 后 `await 15ms` 等 React commit
4. **填价匹配**：用 `SKC@site` 双键精确匹配
5. **全选无数据**：先切"全部"标签再全选
6. **清空状态重新跑**：删 `state.json` + `logs/temu_state_v32.json`

## 3.0 价格门槛

波兰=55, 匈牙利=61, 立陶宛=61, 丹麦=84, 奥地利=73, 斯洛伐克=73, 德国=72, 捷克=72, 意大利=88, 西班牙=88, 葡萄牙=86, 斯洛文尼亚=84, 法国=81, 比利时=78, 荷兰=74, 罗马尼亚=92, 芬兰=132, 瑞典=115
