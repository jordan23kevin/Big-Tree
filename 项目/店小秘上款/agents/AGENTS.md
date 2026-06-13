# AGENTS.md - 店小秘上款2.0 V4 系统总则

## 测试/调试铁律（强制执行）
每次检查、调试、修复功能前，必须从引用 IN01 开始进入编辑页面。
禁止直接使用已有的 quoteEdit 页面进行测试，因为页面状态已被之前操作修改。
只有从引用 IN01 进入的页面才是干净的初始状态。

## 系统架构
state -> workflow -> actions -> state

## 模块职责（强制）
- workflow.py：纯编排，不写 selector/DOM
- browser_ops.py：所有页面操作
- state.py：状态管理，记录每步完成状态
- product.py：SKU 处理、标题缓存
- title_gen.py：豆包交互
- scheduler.py：幂等调度

## 幂等原则
- 每次运行只处理未完成的 SKU 和步骤
- 已完成的步骤直接跳过
- 标题缓存优先，不重复调豆包
## UI操作铁律（强制执行）
所有UI操作必须满足：
1. 元素存在（attached）
2. 元素可见（visible）
3. 元素可交互（interactable）

对于hover触发的元素（如管理分类中的add/delete按钮）：
- 必须先 hover 到父节点上
- 再 wait_for(state="visible") 等待按钮出现
- 最后再 click
- 禁止直接JS click（会导致按钮不存在/不可见的错误）

## 分类维护规则（强制执行）
- 分类树的添加/删除按钮在 hover 父节点后才显示
- 必须使用 Playwright 的 locator.hover() 方法，不能用 JS evaluate 模拟
- 在管理分类弹窗中，创建分类前必须先 hover 父节点标题

## UI操作V3规则（最高优先级）
所有UI操作必须基于"语义+结构"，禁止依赖固定selector。

优先级：
1. 语义（label / 文本）
2. 结构（父子节点）
3. 行为（add / delete / edit）
4. 最后才允许使用selector兜底

click_safe 自动处理：
- 判断元素是否可见 → 不可见则 hover 父节点
- 判断是否需要 scroll
- 自动链式 hover（向上找可见父节点）
- 使用 wait_for 确保元素可交互再 click


## V3 语义定位函数说明

### click_safe(el, parent=None, timeout=5000)
安全点击：自动判断可见性 → 不可见则 hover 父节点 → scroll → wait_for → click

### find_node_by_text(page, text, container=None)
按文本找节点（遍历 .categories-item → .label-title 的 inner_text 匹配）

### find_action_in_node(node, action_type="add")
在节点中找操作按钮（add/delete/edit），通过 .action_icon.add 等 class 定位

### ensure_category_v3(page, levels, in_modal=False)
自动创建缺失的层级链，已存在的自动展开
不依赖硬编码 selector，基于语义+结构驱动

## 已解决问题记录

### 1. 分类 add 按钮不显示
问题：管理分类弹窗中，add 按钮默认隐藏，需 hover 父节点才显示
解决：先 hover .label-title → sleep 0.5s → wait_for visible → click
禁止直接用 JS evaluate click（元素不存在时报错）

### 2. 创建循环不在 mgmt if 块内
问题：expand modal + 创建循环的缩进和 `if await mgmt.count() > 0:` 同级
导致管理分类按钮没找到时，仍然去操作不存在的弹窗元素
解决：将 lines 2276-2339 整体缩进 +4，放入 mgmt if 块内

### 3. SKC 弹窗 input.last 作用域错误
问题：`target.locator("input").last.fill(sku)` 搜索的是整个页面
弹窗在最上层，但填入的是页面背后的 input
解决：改为 `modal.locator("input").last.fill(sku)`，限定在弹窗范围内

### 4. 输入框填充三重引号语法错误
问题：`)(""" + level_name + '")')` 的三重引号拼接导致 SyntaxError
解决：拆分为 js_fill 模板变量 + `js_fill % level_name` 格式化

### 5. 颜色勾选影响尺码
问题：代码在整张"变种属性"card 里找 checkbox，尺码也被选中
解决：只操作 label="颜色" 的 form-item 内的 checkbox

## 分类系统关键问题与最终方案

### 1. CSS 文本截断（分类名只显示首字）
问题：分类树的 `.label-title` 用 CSS 截断了文本（`text-overflow`），`inner_text()` 只返回首字如"全"、"2"
解决：使用 `get_attribute("title")` 获取完整文本，title 属性保存了完整名称

### 2. 分类树嵌套导致 locator 匹配多个元素
问题：`.categories-item` 嵌套结构，`.nth(i).locator(".label-title")` 找到子节点也匹配到
解决：使用 `.first` 限定，确保只取当前节点的直属 label-title

### 3. Add 按钮隐藏（需 hover）
问题：管理分类弹窗中 `.action_icon.add` 默认 `display:none`，hover 父节点后才显示
Playwright 的 `locator.hover()` 无法触发 CSS `:hover` 伪类
解决：**直接用 JS evaluate 点击 add 按钮**（JS 无视 CSS 隐藏状态）
```python
await target.evaluate('(function(){var btn=document.querySelector(...);if(btn)btn.click();})()')
```

### 4. 三重引号字符串拼接 SyntaxError
问题：`})(""" + variable + '")')` 中，三引号 `"""` 在 `("` 后立即关闭，吃掉引号
生成 JS：`...})(2026")` 缺少左引号，导致 `SyntaxError: Unexpected token ')'`
解决：改用单引号字符串拼接，完全避免三引号问题
```python
await target.evaluate('(function(){...if(title==="' + year + '"){...}})()')
```

### 5. Playwright 确认的选择器（从 Playwright 选择器工具提取）
- 管理分类按钮：`getByText('+ 管理分类')`
- 根级添加年份：`getByLabel('管理分类').getByTitle('添加')`
- 年份添加月份：`getByTitle('添加').nth(2)`
- 月份添加日期：`getByTitle('添加').nth(3)`
- 分类节点文本：`title` 属性（非 inner_text）

### 7. filter(has=...) 匹配祖先节点而非目标节点
问题：`target.locator('.categories-item').filter(has=target.locator('[title="2026"]')).first`
匹配的是包含 title="2026" 的 **祖先** `.categories-item`（所有分类），不是 2026 本身
解决：先找 `[title="2026"]` 元素，再用 `xpath=..` 取父节点
```python
title_el = target.locator('[title="2026"]').first
node = title_el.locator('xpath=..')  # 父 .categories-item
```

### 8. 展开树后选日节点逻辑
展开年份→月份时，逐级找 `[title]` 元素 → `xpath=..` 取父节点 → 点 fold-icon
选日节点时：找 `[title="05"]` → `xpath=..` → click
关键：不用 `filter(has_text=...)`，不用 `filter(has=...)`

## 标题处理说明
豆包生成的标题直接使用，不做任何截断或修改。
所有 save_titles 仅负责写入 title.md + JSON 缓存。

### 1. 截断算法（trim_title）
问题：旧代码用 `target = 130 - len(" " + sku)` 拍脑袋估算，实际 Temu 限制是字符宽度
解决：使用 `cw()`（中文=2，英文=1）累加宽度，在 200 宽度内找最后一个逗号截断
```python
def trim_title(title, sku, max_width=200):
    if cw(title) <= max_width: return title
    body = title[:-(1+len(sku))].rstrip()
    r2, w, last_comma = "", 0, -1
    for c in body:
        n = 2 if 中文字符 else 1
        if w + n > max_width - (1+len(sku)): break
        r2 += c; w += n
        if c in ("，",","): last_comma = len(r2)
    if last_comma > 0: r2 = r2[:last_comma].rstrip("，,")
    return f"{r2.rstrip()} {sku}"
```

### 2. do_fill_titles 覆盖截断
问题：`browser_ops.py:2008` 有 `ci.fill(cn_title[:250])`，用字符数硬截断，覆盖了 trim_title 的结果
解决：改为 `ci.fill(cn_title)`，直接填入已截断好的标题

### 3. save_titles 有三份（分散在不同文件）
- `actions/product.py` → 正确，调 trim_title
- `actions/title_utils.py`（被 workflow.py 导入）→ 旧版用 250 宽度，已修复为调 trim_title
- `actions/title_gen.py` → 旧版用 250 宽度，已修复为调 trim_title

### 4. DeepSeek JSON 提取失败
问题：`raw.removeprefix("```json")` 只移除纯前缀，DeepSeek 返回"解释文字+```json+JSON"格式时失败
解决：改用正则 `r"\{.*\}"` 提取 JSON 块

### 5. AI Prompt 引导过长标题
问题：prompt 写"中文100-250字"让 AI 生成长标题，远超 200 宽度限制
解决：改为"中文<=100字末尾含货号"，从源头控制标题长度

### 9. 豆包传图跨SKU累加
问题：多个SKU连续调用 do_doubao_send 时，同一页面的 input[type=file] 会累加图片
上一SKU的图片未被清空，导致豆包同时看到多个SKU的图片，生成多个标题
解决：在 set_input_files(files) 前先 set_input_files([]) 清空文件输入

### 10. 豆包跨SKU串图（最终方案）
问题：同一豆包对话历史累积多款图片，AI在上下文中看到之前SKU的图
双层防护：
1) 上传前 set_input_files([]) 清空文件输入
2) 提示词开头追加强制隔离指令，明确要求只处理当前SKU、忽略历史


## DS0010 全流程测试通过（2026-06-05）
所有10步完整执行成功：doubao_send → reference → title_extract → title_fill → color → images → category → skc_code → pre_publish → publish
标题直接使用豆包生成结果

## 代码模块变更清单
- actions/product.py: save_titles 直接写入，不修改标题
- actions/browser_ops.py: do_fill_titles 去掉[:250]截断；do_extract_title 修复JSON正则解析；do_doubao_send 增加清空文件输入+强制隔离指令
- actions/title_utils.py: save_titles 直接写入，不修改标题
- actions/title_gen.py: save_titles 直接写入，不修改标题

## 跨SKU串图问题的根本原因
### 问题
doubao_send 用 is_step_done() 判断是否跳过，state 残留旧数据导致跳过了传图
没有上传当前SKU的图片 → title_extract 从豆包页面提取到的是上一SKU的标题
### 修复
workflow.py 中 doubao_send 和 title_extract 的触发条件改为以 title_exists() 为准
state 只做幂等加速，不决定是否执行：
- title.md 存在 → 跳过（使用缓存）
- title.md 不存在 → 强制重新传图+提取，不管 state 记录

## 引用后编辑页加载慢
### 问题
do_reference 点击"引用"后固定 sleep(3)，店小秘响应慢时页面仍在loading
### 修复
改为轮询检测 quoteEdit 页面出现（最长 15 秒），出现后再额外等 2 秒渲染

### 11. 引用后loading不消失
问题：quoteEdit 页面出现但 loading 遮罩不消失，页面无法编辑
解决：
1. 等 5 秒 → 刷新页面
2. 再等 3 秒 → 仍未消失则跳转到 add 页面
3. 在 add 页面重新执行完整引用流程（引用产品→搜索IN01→点击引用）
4. 返回 quoteEdit

### 12. 跨SKU时只传图不上款
问题：DS0011完成后，popTemu/add 页面被关闭。DS0012 的 do_reference 找不到 add 页面→ return None → SKU失败
但 doubao_send 在 reference 之前已执行，导致 DS0012~DS0015 只发了图给豆包，没做店小秘操作
解决：
1. 找不到 add 页面时，重新导航到 online 页面再点“创建产品”
2. 去掉 quoteEdit 复用捷径，每个 SKU 都重新引用 IN01

### 13. 闭环修复：reference 提到 doubao_send 之前
问题：先发豆包→再引用，引用失败时图白发了
解决：交换顺序，先 reference 确认成功→再 doubao_send→再 title_extract
reference 失败直接 return False，不浪费豆包资源


### 14. title_extract 循环条件过时
问题：旧条件检测 "英文标题" in body，新提示词不输出标签，条件永不满足
循环跑满60秒后取到不完整文本→提取失败→return False→整个SKU跳过
解决：改为 body.count(sku) >= 2（提示词1次+豆包回复1次）
同时：提取失败时不 return False，改为继续执行（log + 空标题）

### 15. title_extract 循环条件过早满足
问题：提示词含3个<SKU>占位符，替换后prompt有3次货号
count(sku) >= 2 在prompt发送后立即满足，不等豆包回复就去提取
DS0011-13巧合成功（页面短），DS0020+全部失败
解决：改为 count(sku) >= 4（prompt 3次 + 回复 ≥1次）
