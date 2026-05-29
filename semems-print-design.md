---
name: semems-print-design
description: "Semems服装印花设计新款的完整工作流程：参考图编号 → Lovart AI生成 → 套款。"
version: 1.0.0
platforms: [windows]
metadata:
  hermes:
    tags: [design, fashion, printing, lovart, ai-design]
---

# Semems 印花设计流程

## 项目路径

```
D:\Semems\
├── 2印花\              ← 印花设计工作区
│   ├── 5.26\           ← 已完成批次
│   └── 5.27\           ← 当前批次
├── SE0xxx\             ← 款式成品文件夹
│   ├── 白正2_副本.jpg   ← 白色正面
│   ├── 白背2_副本.jpg   ← 白色背面
│   ├── 前幅.png         ← 前幅裁片
│   └── Image xxx_副本.png ← 印花图案
└── 上款\W\             ← 上款系列
```

## 完整流程

### 1. 参考图编号

在 `D:\Semems\2印花\<日期>\` 下，将截图按时间顺序重命名为数字：

```bash
cd "D:/Semems/2印花/5.27"
n=1
for f in $(ls -1 Snipaste_*.png | sort); do
  mv "$f" "${n}.png"
  n=$((n+1))
done
```

### 2. 启动 Lovart（有头模式 Chrome）

```bash
# 关闭所有Chrome
taskkill /F /IM chrome.exe

# 用独立配置启动Chrome（带远程调试）
"C:/Program Files/Google/Chrome/Application/chrome.exe" \
  --remote-debugging-port=9222 \
  --user-data-dir="C:/Users/Administrator/AppData/Local/hermes/chrome-debug-profile" \
  --no-first-run &

# 配置Hermes CDP连接
hermes config set browser.cdp_url http://localhost:9222
```

注意：必须用独立 `--user-data-dir`，否则默认配置文件可能导致CDP端口不响应。

### 3. 登录 Lovart 并新建项目

1. 打开 https://www.lovart.ai/zh/home
2. 登录账号
3. 点击「新建项目」
4. 进入Canvas后，关闭弹窗（跳过品牌套件、语音模式等）
5. 点击右下角 Agent → 选择「图像」模式

### 4. 切换图像模式

在Canvas页面，底部输入区域：
- 点击「Agent」按钮 → 弹出选项 → 点击「图像」
- 确认显示「参考图」上传区和「今天我们要创作什么」输入框

### 5. AI 生成印花

- 上传参考图（1.png ~ 7.png）
- 输入设计描述
- 设置比例和画质（如 1:1, 1K）
- 等待生成

### 6. 套款

- 将生成的印花图存到对应 SE0xxx 文件夹
- 包含：白正/白背/前幅等视图

## 常见问题

- **Chrome CDP 端口不响应**：使用 `--user-data-dir` 指定独立配置目录
- **页面快照为空**：Lovart Canvas 是 tldraw 应用，CDP 快照可能不稳定，可用 `browser_console` 直接执行 JS
- **Agent 按钮找不到**：可能已被弹窗遮挡，先用 JS 关闭弹窗
