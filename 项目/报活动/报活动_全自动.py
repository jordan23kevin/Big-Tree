"""
Temu 报活动 — 全自动一镜到底（Playwright 原生模式）v2.0.0
======================================================
一条命令跑完整个流程：选主题→选站点→选商品→生成模板→核价过滤→上传→导入→报名。
"""
import os, sys, time, subprocess, json
from pathlib import Path
from playwright.sync_api import sync_playwright

# ===== 配置 =====
USER_DATA_DIR = r"C:\Users\Administrator\AppData\Local\Microsoft\Edge\User Data"
MARKETING_URL = "https://agentseller.temu.com/activity/marketing-activity"
DOWNLOADS = os.path.expanduser("~/Downloads")

# 5个活动主题（完整名称，精确匹配）
THEME_NAMES = [
    "【大流量扶持】月末6折冲刺（6月）",
    "【大流量扶持】周末48H大折扣专区（06/20-06/21）",
    "【营销热点】独立日X夏季大促8折专场",
    "【营销热点】独立日X夏季大促85折大促",
    "【大流量扶持】周末48H大折扣专区（06/13-06/14）",
]

# 17个欧洲站点白名单
SITE_NAMES = [
    "波兰站","匈牙利站","立陶宛站","丹麦站","奥地利站","斯洛伐克站",
    "德国站","捷克站","西班牙站","葡萄牙站","斯洛文尼亚站",
    "法国站","比利时站","荷兰站","罗马尼亚站","芬兰站","瑞典站"
]

# 核价脚本路径
PRICE_FILTER = os.path.join(os.path.dirname(__file__), "活动核价.py")


def log(msg):
    t = time.strftime("%H:%M:%S")
    print(f"[{t}] {msg}", flush=True)


def kill_edge():
    """杀死所有 Edge 进程"""
    log("关闭旧 Edge...")
    subprocess.run("taskkill //F //IM msedge.exe", shell=True, stderr=subprocess.DEVNULL)
    time.sleep(3)


def run_price_filter(template_path):
    """运行活动核价过滤"""
    log(f"核价过滤: {os.path.basename(template_path)}")
    result = subprocess.run(
        ["python3", PRICE_FILTER, template_path],
        capture_output=True, text=True, timeout=120
    )
    for line in result.stdout.strip().split("\n"):
        log(f"  {line}")
    # 找输出文件名
    for line in result.stdout.split("\n"):
        if "已保存:" in line:
            filtered = line.split("已保存:")[-1].strip()
            if os.path.exists(filtered):
                return filtered
    return None


def find_new_template(before_time):
    """找生成时间晚于 before_time 的模板文件"""
    import glob
    files = glob.glob(os.path.join(DOWNLOADS, "报名商品信息*.xlsx"))
    # 过滤掉 _已过滤 的文件
    files = [f for f in files if "_已过滤" not in f]
    files.sort(key=os.path.getmtime, reverse=True)
    for f in files:
        if os.path.getmtime(f) > before_time:
            return f
    return None


def main():
    log("=" * 50)
    log("Temu 报活动 — 全自动一镜到底")
    log("=" * 50)

    kill_edge()

    with sync_playwright() as p:
        log("启动 Edge...")
        context = p.chromium.launch_persistent_context(
            USER_DATA_DIR,
            headless=False,
            channel='msedge',
            args=['--remote-debugging-port=9224', '--remote-allow-origins=*'],
            no_viewport=True,
            bypass_csp=True
        )
        page = context.pages[0] if context.pages else context.new_page()

        # ===== ① 导航 =====
        log("导航到营销活动页面...")
        page.goto(MARKETING_URL, wait_until="domcontentloaded", timeout=30000)
        time.sleep(8)

        # ===== ② 打开 Drawer =====
        log("打开批量报名 Drawer...")
        page.locator("button").filter(has_text="批量报名活动").first.click()
        time.sleep(3)

        # ===== ③ 勾选专题活动 =====
        log("勾选专题活动类型...")
        page.evaluate("""() => {
            const drawer = document.querySelector('[class*="Drawer"]');
            const items = [...drawer.querySelectorAll('*')].filter(e =>
                e.innerText && e.innerText.trim() === '专题活动' && e.children.length === 0);
            if (!items.length) return;
            const label = items[0].closest('label');
            const ci = label?.querySelector('[data-testid="beast-core-checkbox-checkIcon"]');
            if (ci) ci.click();
        }""")
        time.sleep(2)
        # 关确认弹窗
        page.evaluate("""() => {
            const modal = document.querySelector('[data-testid="beast-core-modal"]');
            if (modal) {
                const btn = [...modal.querySelectorAll('button')].find(b => b.innerText.trim() === '确认');
                if (btn) btn.click();
            }
        }""")
        time.sleep(1)

        # ===== ④ 选主题 =====
        log("打开主题弹窗...")
        page.evaluate("""() => {
            const drawer = document.querySelector('[class*="Drawer"]');
            const btn = [...drawer.querySelectorAll('button, span')].filter(e =>
                e.innerText && e.innerText.trim() === '修改');
            if (btn.length) btn[0].click();
        }""")
        time.sleep(2)

        log(f"勾选 {len(THEME_NAMES)} 个主题...")
        result = page.evaluate(f"""() => {{
            const modal = document.querySelector('[data-testid="beast-core-modal"]');
            if (!modal) return 'NO_MODAL';
            const rows = modal.querySelector('tbody').querySelectorAll('tr');
            const names = {json.dumps(THEME_NAMES)};
            let count = 0;
            for (let r = 0; r < rows.length; r++) {{
                const tds = rows[r].querySelectorAll('td');
                if (tds.length < 3) continue;
                const n = (tds[2].innerText || '').split('\\n')[0];
                if (names.indexOf(n) >= 0) {{
                    rows[r].scrollIntoView({{block: 'center'}});
                    const ci = rows[r].querySelector('[data-testid="beast-core-checkbox-checkIcon"]');
                    if (ci) {{ ci.click(); count++; }}
                }}
            }}
            return count;
        }}""")
        log(f"  已勾选 {result} 个主题")

        # 点确认
        page.evaluate("""() => {
            const modal = document.querySelector('[data-testid="beast-core-modal"]');
            if (!modal) return;
            const btn = [...modal.querySelectorAll('button')].find(b => b.innerText.trim() === '确认');
            if (btn) btn.click();
        }""")
        time.sleep(1)

        # ===== ⑤ 选站点 =====
        log("选择 17 个欧洲站点...")
        result = page.evaluate(f"""() => {{
            const drawer = document.querySelector('[class*="Drawer"]');
            const head = drawer.querySelector('[data-testid="beast-core-select-header"]');
            if (!head) return 'NO_HEAD';
            head.click();
            const panel = document.querySelector('[class*="ST_dropdownPanel"]');
            if (!panel) return 'NO_PANEL';
            const items = panel.querySelectorAll('li');
            const names = {json.dumps(SITE_NAMES)};
            let count = 0;
            for (let i = 0; i < items.length; i++) {{
                const n = items[i].innerText.trim();
                if (names.indexOf(n) >= 0) {{
                    items[i].scrollIntoView({{block: 'center'}});
                    const ci = items[i].querySelector('[data-testid="beast-core-checkbox-checkIcon"]');
                    if (ci) {{ ci.click(); count++; }}
                }}
            }}
            // 安全检查：取消不在白名单的已选项
            for (let i = 0; i < items.length; i++) {{
                const n = items[i].innerText.trim();
                const checked = items[i].getAttribute('data-checked');
                if (checked === 'true' && names.indexOf(n) < 0) {{
                    const ci = items[i].querySelector('[data-testid="beast-core-checkbox-checkIcon"]');
                    if (ci) ci.click();
                }}
            }}
            head.click();
            return count;
        }}""")
        log(f"  已选 {result} 个站点")
        time.sleep(1)

        # ===== ⑥ 选商品 =====
        log("打开商品选择弹窗...")
        page.evaluate("""() => {
            const drawer = document.querySelector('[class*="Drawer"]');
            const btn = [...drawer.querySelectorAll('button')].filter(b => b.innerText.trim() === '选择商品');
            if (btn.length) btn[0].click();
        }""")
        time.sleep(3)

        # 设100条/页
        log("设为 100 条/页...")
        page.evaluate("""() => {
            const modal = document.querySelector('[data-testid="beast-core-modal"]');
            const sel = modal?.querySelector('[class*="PGT_sizeSelect"] [data-testid="beast-core-select-header"]');
            if (!sel) return;
            sel.click();
            const items = document.querySelectorAll('[class*="ST_dropdownPanel"] li');
            for (let i = 0; i < items.length; i++) {
                if (items[i].innerText.trim() === '100') { items[i].click(); break; }
            }
        }""")
        time.sleep(2)

        # 逐页全选
        log("逐页全选商品...")
        for pg in range(1, 20):
            result = page.evaluate("""() => {
                const modal = document.querySelector('[data-testid="beast-core-modal"]');
                if (!modal) return 'NO_MODAL';
                const ci = modal.querySelector('.add-goods_pagination__73bvr [data-testid="beast-core-checkbox-checkIcon"]');
                if (ci) ci.click();
                const next = modal.querySelector('[data-testid="beast-core-pagination-next"]');
                const disabled = next && next.classList.contains('PGT_disabled_5-120-1');
                const sel = modal.querySelector('.add-goods_right__WAraa')?.innerText?.substring(0, 30) || '?';
                if (disabled) return 'DONE:' + sel;
                next.click();
                return 'NEXT:' + sel;
            }""")
            log(f"  第{pg}页: {result}")
            if result.startswith("DONE"):
                break
            time.sleep(1)

        # 确认关闭
        page.evaluate("""() => {
            const modal = document.querySelector('[data-testid="beast-core-modal"]');
            if (!modal) return;
            const btn = [...modal.querySelectorAll('button')].find(b => b.innerText.trim() === '确认');
            if (btn) btn.click();
        }""")
        time.sleep(1)
        log("商品选择完成")

        # ===== ⑦ 生成模板 =====
        log("生成模板...")
        before_time = time.time()
        page.evaluate("""() => {
            const drawer = document.querySelector('[class*="Drawer"]');
            const btn = [...drawer.querySelectorAll('button')].filter(b => b.innerText?.trim() === '生成模板');
            if (btn.length) btn[0].click();
        }""")
        log("等待下载完成...")
        time.sleep(15)

        template = find_new_template(before_time)
        if not template:
            log("❌ 找不到新生成的模板文件")
            context.close()
            return
        log(f"✅ 模板已下载: {os.path.basename(template)} ({os.path.getsize(template)//1024}KB)")

        # ===== ⑧ 核价过滤 =====
        filtered = run_price_filter(template)
        if not filtered:
            log("❌ 核价过滤失败")
            context.close()
            return
        log(f"✅ 过滤完成: {os.path.basename(filtered)}")

        # ===== ⑨ 上传+导入+报名 =====
        log("上传过滤后的文件...")
        try:
            with page.expect_file_chooser(timeout=15000) as fc_info:
                page.evaluate("""() => {
                    const drawer = document.querySelector('[class*="Drawer"]');
                    const btn = [...drawer.querySelectorAll('button')].filter(b => b.innerText.trim() === '选择文件');
                    if (btn.length) btn[0].click();
                }""")
            fc = fc_info.value
            fc.set_files(filtered)
            time.sleep(3)
        except Exception as e:
            log(f"⚠️ 上传失败: {e}")
            context.close()
            return

        status = page.evaluate("""() => {
            const d = document.querySelector('[class*="Drawer"]');
            return d && d.innerText.includes('已过滤') ? 'FILE_FOUND' : 'FILE_NOT_VISIBLE';
        }""")
        log(f"📋 {status}")

        log("开始导入...")
        page.evaluate("""() => {
            const drawer = document.querySelector('[class*="Drawer"]');
            const btn = [...drawer.querySelectorAll('button')].filter(b => b.innerText.trim() === '开始导入');
            if (btn.length) btn[0].click();
        }""")
        time.sleep(3)

        log("确认并报名活动...")
        page.evaluate("""() => {
            const modal = document.querySelector('[data-testid="beast-core-modal"]');
            if (!modal) return;
            const btn = [...modal.querySelectorAll('button')].filter(b => b.innerText.trim() === '确认并报名活动');
            if (btn.length) btn[0].click();
        }""")
        time.sleep(2)

        log("=" * 50)
        log("🎉 报活动全流程完成！")
        log("=" * 50)

        context.close()


if __name__ == "__main__":
    main()
