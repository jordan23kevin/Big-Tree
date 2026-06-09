# Temu 报活动 快速操作手册

> 脚本: `E:\Claude code\自动核价\报活动.py`（原文件，不可修改）
> 学习成果: `E:\Hermes\项目\报活动\架构.md`

## 触发词
报活动、活动核价、建议零售价、批量报名、temu营销

## 前置条件
- Edge CDP 9222 已启动（`msedge --remote-debugging-port=9222`）
- 已登录 Temu Agent Center（`agentseller.temu.com`）
- Python 环境已安装 `playwright`, `pandas`, `openpyxl`

## 快速命令

```bash
# 我的版本（默认去掉意大利站，17个欧洲站）
cd E:\Hermes\项目\报活动
python 报活动.py full3 6.0 20

# 原文件版本（18个欧洲站含意大利）
cd E:\Claude code\自动核价
python 报活动.py full3 6.0 20
```

## 核心流程
① 导航营销活动页 → ② 读取活动列表 → ③ 打开批量报名抽屉 → ④ 勾选"专题活动" → ⑤ 点击"修改"开主题弹窗 → ⑥ 交叉匹配筛选勾选主题 → ⑦ 确认主题 → ⑧ 选择站点（逐个勾选） → ⑨ 选择商品（全选翻页） → ⑩ 生成模板（只点一次） → ⑪ 活动核价（Excel过滤） → ⑫ 重新打开抽屉 → ⑬ 上传过滤后文件 → ⑭ 开始导入并确认报名

## 关键陷阱
1. **确认按钮**：文本是"确认"不是"确定"
2. **确认按钮点击**：必须用 dispatchEvent(MouseEvent) 链，Playwright click 被拦截
3. **visibleArea 检测**：所有弹窗/抽屉必须用 viewport 交集面积判断是否真实打开，不能依赖 DOM 存在
4. **站点选择**：逐个勾选白名单，先取消"全选"
5. **生成模板**：只能点一次，第二次出空文件
6. **主题勾选**：必须点 `[data-testid="beast-core-checkbox-checkIcon"]`，点 label/input 无效
7. **文件上传**：使用 Playwright `set_input_files()` 上传

## 自定义站点
不要改原文件，用 CLI 参数传自定义列表：
```bash
python 报活动.py full2 6.0 20 波兰站,匈牙利站,...
```
