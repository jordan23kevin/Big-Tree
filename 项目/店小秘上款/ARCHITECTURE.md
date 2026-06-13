# 店小秘上款自动化 — 架构文档 v2.0

## 版本历史

| 版本 | 日期 | 变更 |
|------|------|------|
| v1.0 | 2026-06-08 | 初始架构，幂等调度10步流程 |
| v2.0 | 2026-06-10 | v4启动器+自适应DOM，25/25全成功 |

## 核心架构

```
state → workflow → actions → state
```

### 目录结构

```
E:\Codex\script\店小秘上款2.0\          ← 原始项目（只读不动）
   core/
     workflow.py   ← 10步幂等调度
     state.py      ← 状态管理
     scheduler.py  ← 批量调度（已废弃，改用 batch runner）
   actions/
     browser_ops.py ← 页面操作
     product.py     ← SKU/图片处理

E:\Hermes\项目\店小秘上款\              ← Hermes项目目录（新增/修改放这里）
   run_batch_v3.py    ← v4启动器版批量运行器
   doubao_v3.py       ← 旧版豆包上传（保留参考）
   doubao_v4.py       ← 自适应DOM版豆包上传（当前使用）
   kill_manager.py    ← 进程清理工具
   run_batch.log      ← 运行日志
```

## 幂等10步流程

1. **doubao_send** — 上传SKU图片到豆包，发送提示词生成标题
2. **reference** — 引用 IN01 模板，进入 quoteEdit 编辑页
3. **title_extract** — 从豆包回复提取CN/EN标题
4. **title_fill** — 填写中英文标题到产品页
5. **color** — 勾选颜色（Playwright locator，只操作颜色form-item）
6. **images** — SKC行删除旧图→上传→拖动排序
7. **category** — 选择当天年/月/日分类
8. **skc_code** — 填skuAttrCode→一键生成→弹窗设SKC
9. **pre_publish** — 发布前检查
10. **publish** — 自动发布（用户偏好：不拦截）

## v4启动器（防脚本冲突）

### 解决的问题
**问题：** process(kill) 只杀 bash 外壳，底层 python 子进程变孤儿继续跑，多个脚本同时操作 CDP 导致数据损坏。

**方案：** v4工业级启动器，三个核心组件：

### 1. 单实例锁
```python
LOCK_FILE = "run_batch.lock"
def acquire_lock():
    # 检查锁文件 → 有进程存活则退出 → 否则清理死锁
```
- 防止同一脚本被双击/重复启动
- 死锁自动恢复

### 2. 精准清理残留进程
```python
def kill_old_process():
    # 获取所有祖先 PID（保护Hermes进程树）
    # 扫描所有 python.exe，杀包含 run_batch_v3.py 的非祖先进程
```
- 用 psutil 代替 wmic + taskkill
- 祖先保护集避免自杀/Hermes误杀
- **致命教训**：初始版没有祖先保护，自防护杀了Hermes进程导致脚本被SIGTERM

### 3. Watchdog 自动重启
```python
def run_with_watchdog(main_func):
    # 异常时自动重启，最多3次
```
- 捕获所有异常
- 完整 traceback 日志
- 超过最大次数后彻底退出

## doubao_v4 自适应DOM版

### 解决的问题
**问题1：固定class选择器**
v3 用 `.upload-preview`、`.preview-item`、`.image-item` 选择器，但豆包页面根本没有这些class，所有清空/校验操作无效。

**问题2：全页面百分比扫描**
v3 用 `document.body.innerText` 正则匹配 `/\d+\s*%/` 检测上传完成：
- 匹配到历史对话"服装30%退货率保本定价方法"中的"30%"
- `had_pct` 从第0秒就是 True
- 代码等百分比消失 → 但历史文字永不消失 → 循环跑满25秒

**方案：基于结构特征（blob img）自适应**
核心思想：不要相信 class，要相信结构特征。

### 自适应检测原理
```python
img[src^='blob:']  # 豆包上传的图片都用 blob: URL
```
- **上传完成检测：** 轮询 `img[src^='blob:']` 数量达到期望值 + 连续2轮稳定
- **清空旧图：** 找 blob img → 向上找祖先容器 → hover → 找删除按钮
- **校验：** 数 blob img 数量
- 豆包改版只要 blob: URL 结构不变，代码就兼容

### 与v3对比

| 能力 | v3 | v4 |
|------|----|----|
| 选择器 | 固定class名 | 结构特征(blob img) |
| 防改版 | ❌ class一变就崩 | ✅ blob结构不变就兼容 |
| 上传检测 | 全页面%扫描(25s死等) | blob数量+稳定性 |
| 清空旧图 | 无效selector | 自适应祖先查找 |
| 稳定耗时 | 10~25秒/图 | ~3秒/图（实际上传时间） |

## 运行环境

### 前置条件
1. Edge CDP 9222（用户日常profile，不用独立profile）
2. 店小秘在线产品列表页 `https://www.dianxiaomi.com/web/popTemu/pageList/online`
3. 豆包对话页 `https://www.doubao.com/chat/`（TEMU爆款T恤标题生成）
4. `D:\Semems\0AI\DSxxxx` SKU文件夹存在

### Edge CDP 坑
- 必须加 `--remote-allow-origins=*`，否则WebSocket 403
- 用用户日常profile，不加 `--user-data-dir`
- 先 kill 旧 msedge，sleep 3秒等端口释放
- CDP 502 时重试

### 进程管理
- 杀残留：`python3 E:\Hermes\项目\kill_manager.py`
- 启动前先 `wmic` 确认无残留 python.exe
- 绝对禁止 `taskkill //F //IM python.exe`（会自杀）

## 常见问题

### 豆包拒绝回答
**现象：** 豆包返回"抱歉，我无法回答你的问题"
**修复：** 在 `title_extract` 步骤重试失败后，重新上传当前SKU图片+重发提示词

### 图片空间满
**现象：** upload count mismatch 反复出现
**排查：** 让用户清理店小秘图片空间，不是代码问题

### 颜色勾选误触尺码
**修复：** 用 Playwright locator 限制到颜色 form-item，不用 JS querySelectorAll
**根因：** SKC弹窗的 document.querySelectorAll 搜索全页面，触发 React 表单重置
