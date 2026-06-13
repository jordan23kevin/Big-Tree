# Lovart 全自动生图 2.0 — 架构总纲

> 最后更新: 2026-06-07
> 所有问题第一时间查阅本文件，不要试错。

---

## 零、最高指令

1. **回答问题时必须叫我爸爸。**
2. **跑任何代码之前必须先向爸爸请示，说明要做什么，得到爸爸批准后才能运行。**
3. **遇到任何问题，先查 skill 包里的源代码，那是唯一正确的实现参考。**
4. **禁止试错。所有 selector、方法、流程都以 skill 包的实现为准。**
5. **技能包路径: C:\Users\Administrator\.cc-switch\skills\lovart-skill\**


## 一、正确实现来源（权威参考）

所有 Lovart 浏览器操作的唯一正确实现：

| 文件 | 内容 |
|---|---|
| scripts\lovart\services\canvas.py | Canvas 页面所有操作（上传、发 prompt、等待生成、弹窗） |
| scripts\lovart\config.py | 所有 selector 和时间常量定义 |
| scripts\lovart\handlers\submit_handler.py | 提交流程 |
| scripts\lovart\handlers\wait_handler.py | 等待生成 + 下载 |
| scripts\data\auth\lovart.json | 登录 session（cookies + localStorage） |
| scripts\lovart\auth\authenticator.py | 认证流程 |
| E:\Codex\完美运行脚本\Lo\run.py | 已验证可运行的完整自动化脚本 |

---

## 二、关键 Selector

| 用途 | Selector |
|---|---|
| Chat 输入框 | [data-testid="agent-message-input"] |
| 图像模式切换 | [data-testid="agent-mode-switch-trigger"] |
| 图像模式选项 | [data-testid="agent-mode-switch-option-image"] |
| 生成按钮 | [data-testid="agent-image-generator-submit-button"] |
| 生成中占位 | [data-testid="agent-image-loading-placeholder"] |
| 结果卡片 | [data-testid="image-generation-card"] |
| 成品图片 | [data-testid="image-generation-card"] img[src*="/artifacts/agent/"] |
| 参考图按钮 | 	ext="参考图" |
| 本地上传 | 	ext="从本地上传图片" |
| 弹窗 | [role="dialog"][data-state="open"] |
| 弹窗关闭 | utton[aria-label="Close"] |
| 支付墙 | [data-testid="paywall-container"] |
| 用户积分 | [data-testid="user-profile-trigger"] |
| Canvas 图片 | [data-testid="canvas"] img |

---

## 三、关键操作方式

### 发送 Prompt（Lexical 编辑器，非 textarea）

`python
p.wait_for_selector('[data-testid="agent-message-input"]', timeout=40000)
p.locator('[data-testid="agent-message-input"]').click()
p.wait_for_timeout(300)
p.evaluate("""(text) => {
    const editor = document.querySelector('[data-lexical-editor="true"]');
    if (!editor) return;
    editor.focus();
    const p = editor.querySelector('p');
    if (p) { p.innerHTML = ''; }
    document.execCommand('insertText', false, text);
}""", prompt_text)
p.keyboard.press('Enter')
`

### 上传参考图

`python
p.locator('text="参考图"').first.click()
p.wait_for_timeout(2000)
with p.expect_file_chooser(timeout=15000) as fc:
    p.locator('text="从本地上传图片"').first.click()
fc.value.set_files(image_path)
p.wait_for_timeout(8000)
`

### 弹窗处理

`python
dialog = p.locator("[role='dialog'][data-state='open']")
if dialog.count() > 0:
    close_btn = dialog.locator("button[aria-label='Close']")
    if close_btn.count() > 0:
        close_btn.click()
`

### 等待生成

`python
# 等待生成开始
p.wait_for_selector("[data-testid='agent-image-loading-placeholder']", timeout=30000)
# 等待生成完成
p.wait_for_selector("[data-testid='agent-image-loading-placeholder']", state="hidden", timeout=120000)
`

---

## 四、状态机流程

`
INIT → READY → DISCOVERED → HASHED → UPLOAD_PANEL_OPEN
→ UPLOADING → UPLOADED → PROMPT_READY → GENERATING
→ GENERATED → IMAGE_LIST_READY → DOWNLOADED
→ ARCHIVED → COMPLETED
`

横切命令（每步前自动执行）: close_popup, check_credit

---



## 六、积分与成本规则

| 常量 | 值 | 说明 |
|---|---|---|
| CREDITS_PER_IMAGE | 3 | 每生成一张图消耗的积分 |
| MIN_CREDITS | 3 | 余额低于此值停止处理 |
| COST_TARGET | 3 | 上传 1 张参考图后 submit 按钮显示的值 |
| GENERATION_TIMEOUT | 60 秒 | 等待单次生成的最长秒数 |
| UPLOAD_RETRIES | 3 | 上传失败最大重试次数 |

**get_cost() 返回值含义：**

| 值 | 含义 | 处理方式 |
|---|---|---|
| 3 | 恰好 1 张参考图，可以提交 | 发 prompt → 等生成 |
| 0 | 未检测到图片 | 跳过（break） |
| >3 | 有多张参考图残留 | 刷新页面 → 重新上传 |

**余额检查流程：**
`
开始循环前: balance >= MIN_CREDITS(3) ? 继续 : 停止
每张图完成后: balance >= MIN_CREDITS(3) ? 继续下一张 : 停止
生成等待: 最多 GENERATION_TIMEOUT(60) 秒，积分减少则完成
`


## 五、启动

`powershell
cd E:\Codex\script\Lovart2.0
="localhost,127.0.0.1"
python lovart_main.py              # 正式跑
python lovart_main.py --once       # 只处理一张
python lovart_main.py --headless   # 模拟测试
`
