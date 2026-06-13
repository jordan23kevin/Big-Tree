# Lovart 全自动生图 — 架构文档

> **版本: v4.1.2** | 核心脚本: `run_fixed.py` | 异步 CDP + 三重积分防护
> **更新日期: 2026-06-12**

---

## 设计思想

### 状态驱动，而非点击驱动
每个操作前必先验证 DOM 状态，不盲点。例如上传前必须确认面板已打开、无残留图。

### 异步线性流程
每张图严格串行处理，不上并发。使用 Playwright Async API + `asyncio.run()`。

```
归档源图→上传→验证cost==3→设质量参数→发prompt→等积分减3→下一张
全部完成或积分<3 → 统一下载（日期序号命名）
```

### 三重积分防护（核心安全机制）
1. **上传前**: `aensure_no_generating()` — 确保页面没有正在生成的任务
2. **上传后**: `acheck_cost_after_upload()` — submit 按钮的 cost 必须 == 3
3. **生成后**: `pre - cur == 3` — 积分减少必须精确等于3，不是3就 `sys.exit(1)`

---

## 版本历史

### v4.1.2（2026-06-12）— 速度优化 + 去重下载 + 弹窗处理

**五大改进：**

| 改进 | 原来 | 现在 | 节省 |
|------|:----:|:----:|:----:|
| 去掉重复 cost 验证 | 上传后等 5 秒再读 cost | 瞬间读取 | 5 秒/张 |
| 生成完成快速检测 | 首次检查无生成也 sleep 5 秒 | 首次无生成直接返回 | 5 秒/张 |
| 参考图面板展开 | 等 2 秒 | 等 0.5 秒 | 1.5 秒/张 |
| 下载 md5 去重 | 每次统一下载全部重下 | 已有 md5 的跳过 | 无限 |
| 弹窗自动关闭 | 没处理"暂时跳过" | 已加入关闭列表 | — |

**详细改动：**

1. **去掉重复 cost 验证** — `aupload_file_with_reset` 已确认 cost>=3，主循环中不再调 `acheck_cost_after_upload`（等 5 秒），改用 `aget_cost` 瞬间读取
   - 代码位置：第 427 行 `cost = await aget_cost(page)`

2. **`aensure_no_generating` 快速通道** — 首次检测发现没有 Generating 且没有 loading placeholder 时，直接 return True，不进入 5 秒等待循环
   - 代码位置：第 102-110 行

3. **`aensure_ref_panel_open` 缩短等待** — `wait_for_timeout(2000)` → `wait_for_timeout(500)`
   - 代码位置：第 159、165 行

4. **下载 md5 去重** — `adownload_batch` 中下载前先计算图片 md5，与 Lovart/ 目录已有文件对比，重复则跳过
   - 代码位置：第 310-324 行

5. **弹窗处理** — 在 `aupload_file_with_reset` 的开头弹窗关闭列表中加入 `button:has-text("暂时跳过")`，自动关闭 Lovart 的年会员促销弹窗

### v4.1.1（2026-06-12）— 上传前先归档 + 点空白关面板 + 日期序号命名

**三个问题：**

| 问题 | 现象 | 根因 |
|------|------|------|
| 重复生图 | 同一张源图被多次上传到 Lovart 生成 | 源图在生图完成后才归档，脚本中途被杀→源图还在源目录→下次启动重新处理 |
| 面板不关 | 质量参数面板一直开着挡住后续操作 | 多次 Escape 只关一层子面板，多层面板关不干净 |
| 文件名不规范 | `Snipaste_..._gen_01.png`，难以按日期查找 | 命名规则沿用原文件名前缀 + gen 序号 |

**解决方案：**

1. **上传前先归档** — `img.replace(ARCHIVE / img.name)` 在 upload 之前执行
   - 即使脚本中途被杀/卡死，源图已在归档目录，下次扫描不会重复处理
   - 归档失败时回退使用原文件路径，不阻塞流程
   - 生图完成后只记录 md5 到 track，不再搬文件（已在归档中）
   - 代码位置：`run_fixed.py` 第 385-398 行

2. **点空白处关面板** — 选完 low/auto 后点 canvas 空白区域
   - 1 次 Escape 确保焦点在面板上
   - 点 `[data-testid='canvas']` 中央空白区，浏览器自动关闭面板浮层
   - 找不到 canvas 时 fallback 点 `body`
   - 代码位置：`areload_and_reset_params()` + 主循环质量检查

3. **日期序号命名** — 下载到 Lovart/ 的文件按 `YYMMDD_序号.png`
   - 查 Lovart 目录已有今天日期的文件，找最大序号
   - 新文件从最大序号+1 开始命名
   - 代码位置：`adownload_batch()` 第 278-292 行

### v4.1.0（2026-06-12）— 修复 async file_chooser + 无对话框上传

**问题：** connect_over_cdp 下文件上传对话框弹出、async 模式下 `file_chooser.set_files()` coroutine 未 await

**解决方案：**
1. `expect_file_chooser` 的 value 是 coroutine，必须 `await fc_info.value` 再 `await fc.set_files()`
2. Playwright 的 `expect_file_chooser` 自动拦截原生对话框，不需要额外 JS 拦截
3. 面板关闭改为点 canvas 空白区域

### v4.0.0（2026-06-11）— 全面异步 + 工业级重连

**问题：** sync_playwright + CDP 在 while True 重连时残留 asyncio 事件循环，导致 "Playwright Sync API inside asyncio loop" 错误。

**解决方案：** 全面迁移到 Playwright Async API + `asyncio.run()` 每次全新事件循环。

**自防护：** 启动时用 psutil 杀掉其他 run_fixed.py 进程。

---

## 主循环流程（v4.1.1）

```
┌─ 自防护：杀残留 run_fixed 进程
│
├─ asyncio.run(cdp_session())
│
│   ┌─ async def cdp_session():
│   │   playwright = await async_playwright().start()
│   │   browser = await playwright.chromium.connect_over_cdp(CDP_URL)
│   │   page = 找到 canvas 页面（url 含 "canvas"）
│   │
│   │   while True:
│   │   ├─ 心跳: await page.title()
│   │   │
│   │   ├─ 读取 track 文件（已完成 md5 列表）
│   │   │
│   │   ├─ 归档已被 track 但仍留在源目录的文件（安全网）
│   │   │
│   │   ├─ 扫描源目录 → 自然排序 → 过滤 todo
│   │   │
│   │   ├─ 没有新图 → sleep(10) → continue
│   │   │
│   │   ├─ 积分不足 (<3) → 统一下载 → sleep(30) → continue
│   │   │
│   │   ├─ 对每张图 (for img in todo):
│   │   │   ├─ 检查归档中已有 → skip
│   │   │   │
│   │   │   ├─ ⚠️ **上传前先归档** img.replace(ARCHIVE / img.name)
│   │   │   │
│   │   │   ├─ aensure_no_generating() — JS搜"Generating"
│   │   │   │
│   │   │   ├─ aupload_file_with_reset():
│   │   │   │   ├─ 关弹窗
│   │   │   │   ├─ 检查面板残留(cost>1? → areload_and_reset_params)
│   │   │   │   ├─ aensure_ref_panel_open() → 打开参考图面板
│   │   │   │   ├─ 上传: 优先 set_input_files → fallback file_chooser
│   │   │   │   └─ acheck_cost_after_upload() → 必须==3
│   │   │   │
│   │   │   ├─ 检查/设置质量参数:
│   │   │   │   ├─ 按钮文本不含"低"? → 选"低"
│   │   │   │   └─ **点 canvas 空白处关面板**
│   │   │   │
│   │   │   ├─ 发 prompt: textarea.fill(pt) + Enter
│   │   │   │
│   │   │   ├─ 等待生成 (120秒超时):
│   │   │   │   ├─ 每5秒 check_chat_error
│   │   │   │   │   → "模型临时错误"? 重新上传+提交
│   │   │   │   ├─ pre - cur == 3 → ✅ 完成
│   │   │   │   │   ├─ done.append(h)
│   │   │   │   │   ├─ 保存 track 文件
│   │   │   │   │   └─ gen_done = True, break
│   │   │   │   ├─ cur != pre → ❌ 积分异常 → sys.exit(1)
│   │   │   │   └─ 超时 → restart_batch = True
│   │   │   │
│   │   │   ├─ 超时 → 整批重来
│   │   │   └─ 积分不足 → break 去统一下载
│   │   │
│   │   └─ ═══ 统一下载 ═══
│   │       ├─ adownload_batch():
│   │       │   ├─ 收集 canvas 上所有 img src
│   │       │   ├─ 按 **日期序号** 命名: 260611_54.png
│   │       │   └─ 接续已有文件序号
│   │       ├─ 积分<3 → sleep(30) 等充值
│   │       └─ 全完成 → sleep(5) 再扫描
│   │
│   └─ except → finally 清理 → run_forever 重连
```

---

## 关键函数

| 函数 | 作用 | 关键细节 |
|------|------|----------|
| `aget_c(p)` | 读取用户积分余额 | 从 `[data-testid=user-profile-trigger]` 提取数字，失败返回 -1 |
| `aget_cost(p)` | 读取 submit 按钮预计消耗 | 从 `[data-testid=agent-image-generator-submit-button]` 提取 |
| `acheck_chat_error(p)` | 聊天区错误检测 | 只检测"模型发生临时错误"/"不消耗积分"/"temporary error" |
| `aensure_no_generating(p)` | 确保无生成任务 | JS 搜 "Generating" + loading placeholder 检测，180 秒超时 |
| `aensure_ref_panel_open(p)` | 打开参考图面板 | Escape→点击"参考图"→验证可见，不可见重试 |
| `areload_and_reset_params(p)` | 刷新后重置参数 | 模型 GPT Image 2 + 质量低 + size auto + 点空白关面板 |
| `aupload_file_with_reset(p, ref)` | 上传文件 | 关弹窗→清残留→开面板→set_input_files→file_chooser |
| `acheck_cost_after_upload(p)` | 上传后验证 cost | 等至多 5 秒让 cost 稳定，返回最终值 |
| `adownload_batch(p, stem)` | 统一下载 | fetch + blob + base64，按日期序号 `YYMMDD_序号.png` 命名 |
| `natural_key(s)` | 自然排序 | `img2.png < img10.png` |

---

## 积分检测（核心安全机制）

```
预读积分: pre = aget_c(p)
           |
    ┌──────┴──────┐
    │  循环等待    │  (for sec in range(120), await asyncio.sleep(1))
    │              │
    │  cur = aget_c(p)
    │              │
    │  if cur < 0: │  ← 读数失败，跳过本次循环
    │    continue  │
    │              │
    │  每5秒查错误  │  ← 模型临时错误? 重传重发
    │              │
    │  pre-cur==3? │──→ ✅ 生成完成 → 记录 track
    │              │
    │  cur != pre? │──→ ❌ 积分异常 → sys.exit(1)
    └──────┬──────┘
           │
      (超时120s) → restart_batch = True → 整批重来
```

### 关键规则（严格执行）
- **积分减少必须是恰好 3**。减5/6说明面板有多张图或参数不对
- **`if aget_c(p) < pre` 是错误写法**：`aget_c()` 返回 -1 时永远成立。必须先验证 `cur >= 0`
- **`gen_done` 后必须 break 退出 retry 循环**

---

## 文件上传方案

### connect_over_cdp 下文件上传的正确方法

```python
# ✅ 正确：await fc_info.value 拿到 FileChooser 对象
async with page.expect_file_chooser(timeout=15000) as fc_info:
    await page.locator('text="从本地上传图片"').first.click()
fc = await fc_info.value  # ⚠️ 必须先 await
await fc.set_files(ref_path)
```

### 已知限制（connect_over_cdp）

| 方法 | 结果 |
|:----|:----:|
| `fi.set_input_files(ref_path)` | ❌ files.length=0 |
| `DataTransfer + files 属性注入` | ❌ 只读属性 |
| `file_chooser.set_files()` | ✅ **有效**，不弹对话框 |

---

## 下载命名规则（v4.1.1）

### 规则
- 格式：`YYMMDD_序号.png`（如 `260611_54.png`）
- 序号自动接续：查 Lovart 目录已有今天日期的文件，从最大序号+1 开始
- 不同日期的文件独立编号：`260610_01.png`、`260611_01.png`

### 实现
```python
# adownload_batch() 中
today = datetime.now().strftime("%y%m%d")
prefix = today + "_"
max_n = max((int(f.stem[len(prefix):]) for f in OUT.iterdir()
             if f.suffix == ".png" and f.stem.startswith(prefix)), default=0)

# 新文件从 max_n+1 开始
out_name = f"{today}_{max_n + i + 1:02d}.png"
```

---

## 面板关闭方案（v4.1.1）

### 正确做法：点空白处关面板

```python
# ✅ 1次 Escape 确保焦点
await page.keyboard.press("Escape")
await page.wait_for_timeout(300)

# ✅ 点 canvas 空白处关面板
canvas = page.locator("[data-testid='canvas']").first
bx = await canvas.bounding_box()
if bx:
    await page.mouse.click(bx.x + bx.width/2, bx.y + bx.height/2)
    await page.wait_for_timeout(500)
```

### 为什么点空白处比 Escape 好
Escape 可能只关一层子面板（多层嵌套时效率低），点 canvas 空白区域让浏览器自动关闭整个面板组件，即使有多层子面板也能一次性关闭。

---

## 自防护机制

启动时自动扫描所有 python.exe 进程，杀掉其他 `run_fixed.py` 残留进程：

```python
import psutil
_my_pid = os.getpid()
_ancestors = {_my_pid}
for p in psutil.Process(_my_pid).parents():
    _ancestors.add(p.pid)
for p in psutil.process_iter(['pid','name','cmdline']):
    if p.info['pid'] in _ancestors or p.info['pid'] == _my_pid:
        continue
    if 'run_fixed.py' in ' '.join(p.info['cmdline'] or []):
        p.kill()
```

---

## 运行方式

### 启动 Chrome
```bash
# 杀旧 Chrome + 启动 CDP
taskkill //F //IM chrome.exe
"C:/Program Files/Google/Chrome/Application/chrome.exe" \
    --remote-debugging-port=9222 \
    --user-data-dir="C:\ChromeTempProfile" \
    --no-first-run
```

### 启动脚本
```bash
cd /e/Hermes/项目/Lovart
.venv/Scripts/python.exe -u run_fixed.py
```

### 用户触发
爸爸说 **"跑lo"** 或 **"lo"** → 先检查 CDP / canvas 页面 / 积分状态 → 有就直接跑，不用默认等登录。

---

## 行为准则（爸爸要求）

1. **🔴 改代码前必须先说明思路获批准** — 最高准则，违反即严重违规
2. **所有用户可见输出必须用中文**（LOG级别信息除外）
3. **积分/cost 等数字验证必须精确**，不能模糊判断（==3 不是 <=3）
4. **上传前先归档** — 防止中断后重复生图
5. **选完质量面板后点空白处关闭** — 不靠 Escape
6. **下载按日期序号命名** — YYMMDD_序号.png，接续已有文件
7. **不要死等60秒** — 用 20-30 秒间隔快速轮询
8. **启动前先检查浏览器状态** — 可能 canvas 已经开好了

---

## 项目文件结构

```
E:\Hermes\项目\Lovart\
├── run_fixed.py          ← v4.1.1 async 版主脚本（当前生产版本）
├── prompt.md             ← 生成提示词模板
├── ARCHITECTURE.md       ← 本架构文档
├── run_bg.bat            ← 后台启动批处理
├── start_chrome.bat      ← Chrome 一键启动
└── references/
    ├── 2026-06-10-check-chat-error-fix.md
    ├── 2026-06-11-async-migration.md
    ├── 2026-06-11-epipe-cdp-reconnect-issue.md
    ├── 2026-06-12-early-archive-fix.md
    ├── 2026-06-12-quality-panel-close-fix.md
    └── runpy-production-fixes.md
```

---

## 数据目录

```
D:\Semems\2印花\ai\          ← 源图目录（待处理的印花图）
├── Lovart\                   ← 下载结果
├── 归档\                      ← 已处理的源图
└── .lovart_track.json        ← 已处理图片的 md5 追踪
```
