# SKILL.md - 店小秘上款2.0 V4 幂等调度

## 触发词
店小秘上款 / DS SKU / 幂等调度

## 测试前准备（强制）
每次检查/调试/修复前，必须执行引用 IN01 流程进入编辑页。
禁止复用已被操作过的 quoteEdit 页面。

## 幂等执行流程
1. 扫描 SKU 目录 → 检查 state 中各步骤完成状态
2. 已完成的步骤直接跳过
3. 只执行未完成的步骤
4. 每步完成后更新 state

## 步骤列表
1. doubao_send — 发豆包（异步，不等回复）
2. reference — 引用 IN01 → 进编辑页
3. title_extract — 从豆包提取标题 + save_titles 校验
4. title_fill — 填写中英文标题
5. color — 勾选颜色（只操作 label="颜色" 的 form-item，不影响尺码）
6. images — 删除→上传→排序→刷新素材图
7. category — 选择分类
8. skc_code — SKC 货号
9. pre_publish — 发布前检查
10. publish — 发布

## 核心原则
- 每次只做缺的，不重复已完成的
- 标题缓存优先，不重复调豆包
- state 记录每步状态，支持断点续传

## 完整 10 步流程（DS SKU 上款）

### 0. 启动前准备
1. Edge 启动 CDP 端口 9222
2. 用户在 Edge 登录豆包 + 店小秘
3. 扫描 D:\Semems\0AI\ 下的 SKU 文件夹
4. 检查 state 中各步骤完成状态

### 1. doubao_send — 发豆包（异步）
检查 title.md 是否存在 → 存在则跳过
无缓存：传图 → 填提示词 → 按 Enter → 不等待回复，立即回来做店小秘

### 2. reference — 引用 IN01
- 打开 pageList/online 页面
- hover "引用产品" → 点"引用现有产品"
- 搜索框输入 "IN01" → 回车搜索
- 点击搜索结果中的"引用"按钮
- 滚动到底部再滚回（加载完整页面）

### 3. title_extract — 提取标题
从豆包页面轮询等回复（最多 60s，2s/次）
取页面文本最后 8000 字 → DeepSeek API 提取 JSON
校验：中文宽度 ≤ 250，英文长度 ≤ 200，末尾含货号

### 4. title_fill — 填写标题
label="产品标题" → Ctrl+A → Delete → fill(cn_title)
label="英文标题" → Ctrl+A → Delete → fill(en_title)

### 5. color — 勾选颜色
只操作 label="颜色" 的 form-item 内的 checkbox
从文件名解析颜色（white→白色，black→黑色等）
勾选匹配的颜色，取消勾选不匹配的颜色
**禁止** 操作其他 form-item（如尺码）的 checkbox

### 6. images — 图片处理
1. 强制加载（滚动到底→1s→滚动到顶）
2. 删除 SKC 表格中白色行的第一张图
3. 点击"选择图片" → 上传 T恤图片（只上传白正*.jpg，跳过印花/贴图）
4. 等待"上传成功" toast
5. 拖动新图片到第一位（分 10 步平滑移动）
6. 点击素材图"刷新"按钮

### 7. category — 选择分类（V3 版）
1. 点击店小秘分类区域 → 展开树
2. 展开"全部分类" → 获取所有分类名
3. 如果当天日期不在树中 → 打开管理分类
4. V3 自动创建：ensure_category_v3([2026, 6月, 05], in_modal=True)
5. 关闭弹窗 → 展开年→月（只点 fold-icon）
6. 选日节点 → 确定关闭

### 8. skc_code — SKC 货号
1. 遍历 skuAttrCode 输入框全部填入当前货号
2. 点击"一键生成"（精确匹配 innerText）
3. 弹窗中填入 SKU → 点"设置"
**注意**：`modal.locator("input").last.fill(sku)` 必须限定在 modal 内

### 9. pre_publish — 发布前检查
滚动到底部 → 确认发货时效 → 运费模板

### 10. publish — 发布
hover "发布" → 选"立即发布" → 关闭结果弹窗

## 并行模型
Thread A：豆包生成标题（异步，不等回复）
Thread B：店小秘操作（引用产品、选分类、填信息等）
回填标题时自动切换 Thread A → B

## 已知问题与解决方案

| 问题 | 原因 | 解决 |
|------|------|------|
| 分类 add 按钮不显示 | hover 后才出现 | click_safe 自动判断 + wait_for |
| 创建循环不在 mgmt 块内 | 缩进错误 | 整体 +4 缩进 |
| SKC 弹窗不填 SKU | input.last 作用域在页面 | 改为 modal.locator |
| 三重引号 SyntaxError | 字符串拼接冲突 | 拆分为模板 + %s 格式化 |
| 颜色勾选影响尺码 | 搜索范围过大 | 限定 label="颜色" 的 form-item |

## 分类创建流程（最终确认版）

### 入口
在 Temu 产品编辑页（quoteEdit），点击店小秘分类选择区域 → 弹出分类树模态窗

### 判断是否需要创建
1. 展开所有分类（点击 `.categories-item.is-all .fold-icon`）
2. 遍历 `.categories-item` 节点，读 `title` 属性获取完整分类名
3. 如果当天的日期（如 "05"）不在树中 → 进入创建流程

### 创建流程
1. 点击 `getByText('+ 管理分类')` → 打开管理分类弹窗
2. 展开管理弹窗中的全部分类树
3. 逐级创建：

| 层级 | 父节点 | 添加按钮选择器 | 输入名称 |
|------|--------|---------------|---------|
| 年份 | 全部分类 | `getByLabel('管理分类').getByTitle('添加')` | 2026 |
| 月份 | 2026 | `getByTitle('添加').nth(2)` | 6月 |
| 日期 | 6月 | `getByTitle('添加').nth(3)` | 05 |

4. 点击添加按钮后，`input[type=text].last` 输入名称 → Enter
5. 关闭管理弹窗 → 重新打开分类树 → 选择日期节点

### 关键实现细节
- add 按钮默认隐藏（hover 触发），**必须用 JS evaluate 直接 click**（Playwright click 会检查可见性导致超时）
- 查找父节点用 `title` 属性匹配（不用 `has_text`，CSS 截断了文本）
- JS 代码用单引号字符串拼接，避免三重引号语法错误
- 关闭弹窗用 `close_open_modals()` 函数

### 已踩过的坑（禁止重犯）
- ❌ 用 `has_text=year` 匹配 → inner_text 被截断只显示首字 → 匹配失败
- ❌ 用 `locator.hover()` 触发 add 按钮 → Playwright 无法触发 CSS :hover → 按钮仍不可见
- ❌ 用三引号字符串拼接参数 → `""")` 错误关闭字符串 → SyntaxError
- ❌ 用 `nth()` 定位 → 嵌套结构导致 locator 匹配到子节点 → strict mode 错误
- ✅ 最终方案：JS evaluate 直接 click + 单引号拼接 + title 属性匹配

## 完整 10 步流程（确认可执行）
| 步骤 | 功能 | 状态 |
|------|------|------|
| 1 | doubao_send — 发豆包（异步） | ✅ 有缓存则跳过 |
| 2 | reference — 引用 IN01 进入编辑页 | ✅ |
| 3 | title_extract — 从豆包提取标题 | ✅ 有缓存则跳过 |
| 4 | title_fill — 填写中英文标题 | ✅ |
| 5 | color — 勾选颜色（只操作 label="颜色" form-item） | ✅ |
| 6 | images — 删除→上传→排序→刷新 | ✅ |
| 7 | category — 创建分类→选择日节点 | ✅ V3 版本 |
| 8 | skc_code — SKC 货号填号→一键生成→弹窗设置 | ✅ |
| 9 | pre_publish — 发布前检查 | ✅ |
| 10 | publish — 发布 | ✅ |

## 2026-06-05 完整测试通过
DS0010 全流程执行成功：reference → title → color → images → category → skc_code → pre_publish → publish

## 标题处理规则（2026-06-05）
豆包生成的标题直接使用，不做任何截断
save_titles 仅负责写入 title.md 和 JSON 缓存

## DS0010 全流程测试结果（2026-06-05）
| 步骤 | 耗时 | 结果 |
|------|------|------|
| doubao_send | 即时 | ✅ 异步发豆包 |
| reference | ~3s | ✅ 引用 IN01 |
| title_extract | ~5s | ✅ 提取+截断到 200 宽度 |
| title_fill | ~1s | ✅ 填入 112 字符 |
| color | ~2s | ✅ 只操作颜色区域 |
| images | ~10s | ✅ 上传+排序+刷新 |
| category | ~5s | ✅ 创建05日分类 |
| skc_code | ~3s | ✅ 填号+弹窗设置 |
| pre_publish | ~1s | ✅ |
| publish | ~2s | ✅ 发布成功 |
| **总计** | **~32s** | **全流程 True** |

## 幂等调度使用
```bash
# 查看状态
python -c "from core.scheduler import status; status()"
# 运行一次（自动跳过已完成的 SKU 和步骤）
python -c "from core.scheduler import run_scheduler; run_scheduler()"
# 只运行单个 SKU
python -c "from core.workflow import process_sku; process_sku('DS0010')"
```

## 豆包图片隔离流程（2026-06-05 最终版）
每个SKU执行 do_doubao_send 时：
1. set_input_files([]) 清空文件输入
2. set_input_files([当前SKU图片]) 只传当前款
3. 提示词开头插入强制隔离指令：
   【强制规则】只处理当前上传的图片（{sku}）。忽略所有历史图片、历史SKU、历史对话。只输出当前SKU对应的唯一标题。
4. 读取 doubao-temu-title-prompt.md 主提示词
5. 末尾追加结尾直接加：{sku}
6. 发送

## AI prompt 中文标题长度控制
- 提示词中写"中文<=100字"（从"中文100-250字"修改）
- save_titles 调 trim_title 二次保底，截断到200宽度内
- do_fill_titles 直接填入已截断标题，无额外字符截断

## 调用链（标题处理完整路径）
workflow.py → do_extract_title() 提取标题 → title_utils.save_titles() 写盘 title.md → get_cached_title() 读取 → do_fill_titles() 直接填入

## 已修复的问题汇总
| 问题 | 影响 | 修复 |
|------|------|------|
| DeepSeek JSON 解析用 removeprefix | 返回带解释文字时解析失败 | 改用正则提取JSON块 |
| save_titles 三份各自为政 | title_utils/title_gen 用250宽度 | 全改为调 product.trim_title |
| AI prompt 写100-250字 | AI生成过长标题 | 改为<=100字 |
| 豆包 input[type=file] 不自动清空 | 跨SKU累加图片 | set_input_files([]) 清空 |
| 豆包对话历史看得到之前SKU的图 | AI串款，生成多款标题 | 加强制隔离指令 |


## 最终版：完整 10 步流程详解（锁定版）

### Step 1: doubao_send
文件：actions/browser_ops.py → do_doubao_send()
- 读取当前SKU目录所有图片
- set_input_files([]) → set_input_files(files)
- 等待百分比进度条出现→消失
- 提示词 = 强制隔离指令 + 主提示词（替换<SKU>为货号）
- 记录当前页面长度

### Step 2: reference
文件：actions/browser_ops.py → do_reference()
- 清理旧 add/quoteEdit 页面
- 导航online→点创建产品→引用IN01
- 等 quoteEdit 出现+loading消失

### Step 3: color
文件：actions/browser_ops.py → do_set_color(target, sku_dir)
- 从文件名自动识别颜色
- 只操作变种属性→颜色区域的checkbox

### Step 4: images
文件：actions/browser_ops.py → do_process_images(target, sku_dir, color_images)
- get_color_images() 按颜色分组
- 解析SKC表格每行颜色
- 逐行：删除→上传匹配颜色→拖动到第一
- 行间清理残留弹窗

### Step 5: category
文件：actions/browser_ops.py → do_select_category()
- 树已全展开，直接选日节点
- 不存在则管理弹窗创建

### Step 6-10
skc_code → pre_publish → title_extract → title_fill → publish

## 已解决问题汇总（15个）

## 触发口令
用户说“店小秘”或“上款”→执行此文档锁定的完整流程。禁止更改流程顺序、禁止修改标题、禁止新增截断逻辑。如有新的需求，先更新此文档再改代码。
