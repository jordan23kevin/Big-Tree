# 店小秘上款优化记录（2026-06-12）

## 项目迁移
- 整个上款项目从 `E:\Codex\script\店小秘上款2.0` 复制到 `E:\Hermes\项目\店小秘上款`
- `run_batch_v3.py` 不再引用原项目，改为引用本地 `actions/core`
- 原文件保持只读不动

## 豆包上传优化

### 问题1：传素材图（不应传印花 PNG）
**修复**：只传含"正"或"背"的文件（白正2_副本.jpg / 黑正_副本.jpg），排除素材 PNG

### 问题2：blob 计数包含聊天历史图
**修复**：`wait_upload_complete` 接受 container 参数，只数上传区域内的 blob

### 问题3：冗余校验
**修复**：去掉 `verify_upload`，只保留 `wait_upload_complete`

### 问题4：超时太长
**修复**：25s → 5s，轮询 300ms → 100ms

### 问题5：发提示词前扫描全文
**修复**：去掉 `document.body.innerText` 扫描和 `before_len`，直接 fill + Enter

## 图片处理优化

### 问题1：轮询太慢
**修复**：`_poll_count` 默认间隔 0.3s → 0.1s，上传后轮询 0.5s → 0.1s

### 问题2：上传按钮等待
**修复**：`await asyncio.sleep(0.5)` → 0.2s

### 问题3：文件选择器超时
**修复**：20s → 5s

## 通用优化（browser_ops.py）
- 3.0s 等待 → 1.5s（7处）
- 2.0s 等待 → 1.0s（5处）
- 1.5s 等待 → 0.8s（6处）
- title_extract 轮询 2s → 0.5s
