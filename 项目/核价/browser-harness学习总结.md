# Browser Harness 学习总结

> 来源: https://github.com/browser-use/browser-harness
> 学习日期: 2026-06-08

## 核心设计理念

### 1. 坐标优先（Coordinate-first）

browser-harness 的核心理念是**截图→点坐标→截图验证**，而不是找 DOM 元素。

```
capture_screenshot() → 看图找目标 → click_at_xy(x, y) → capture_screenshot() 验证
```

优势：
- 穿透 iframe / shadow DOM / 跨域页面（坐标点击在浏览器 compositor 层处理）
- 无需关心 DOM 选择器是否匹配、类名是否带哈希
- 对 React/Angular 等框架无感

### 2. 原生 CDP，轻量无依赖

- 直接 WebSocket 连 Chrome，不用 Playwright/Puppeteer
- 核心 4 个文件 ~1000 行
- `cdp('Domain.method', params)` 一行搞定任何浏览器操作

### 3. 自学习 Agent Helpers

- `agent-workspace/agent_helpers.py` — agent 在运行中自己写 helper
- 遇到需要适配的网站，agent 把方案写到 helper 里，下次直接用
- 类似我的 skill 机制

### 4. Domain Skills（按站点技能）

- `agent-workspace/domain-skills/<site>/` — 社区贡献的逐站点操作手册
- 包含选择器、流程、注意事项
- 需要 `BH_DOMAIN_SKILLS=1` 开启

### 5. Daemon 架构

- 后台 daemon 持有 CDP WebSocket 连接
- 通过 IPC socket 接收命令
- 避免每次操作重新握手

## 关键 Helper 函数

| 函数 | 说明 | 对应 Hermes 工具 |
|------|------|-----------------|
| `capture_screenshot()` | 截屏 | `browser_vision` |
| `click_at_xy(x, y)` | 坐标点击 | 无直接对应 |
| `cdp(method, params)` | 原始 CDP | `browser_cdp` |
| `js(expression)` | 执行 JS | `browser_console(expression=...)` |
| `new_tab(url)` | 开新标签页 | `browser_navigate` / CDP |
| `page_info()` | 页面信息 | `browser_snapshot` 部分 |
| `wait_for_load()` | 等加载完成 | 无直接对应 |
| `wait_for_element()` | 等元素出现 | 无直接对应 |
| `type_text(text)` | 输入文本 | `browser_type` |
| `fill_input(selector, text)` | 填入输入框 | `browser_type` |
| `upload_file(selector, path)` | 上传文件 | CDP `DOM.setFileInputFiles` |
| `goto_url(url)` | 导航 | `browser_navigate` |
| `list_tabs()` | 列出标签页 | CDP `Target.getTargets` |
| `switch_tab(target)` | 切换标签页 | CDP `Target.activateTarget` |
| `ensure_real_tab()` | 确保有效标签 | 无直接对应 |
| `drain_events()` | 排干事件 | 无 |

## 值得集成的设计

1. **坐标点击模式**：screenshot → click_at_xy → screenshot 验证，适合复杂页面（ifram/Temu 的 React 合成事件）
2. **页面空闲检测**：`wait_for_network_idle()` 监听 Network 事件判断页面加载完成
3. **SPA 等待**：`wait_for_element(selector, visible=True)` 等 SPA 渲染完成
4. **加载轮询**：`wait_for_load()` 轮询 `document.readyState`
5. **标签页恢复**：`ensure_real_tab()` 自动切回有效标签页
