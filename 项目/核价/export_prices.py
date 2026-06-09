"""
核价结果导出 v4 — 真实可见抽屉安全版

修复点：Temu 会残留 offscreen Drawer_content，不能取第一个 Drawer_content。
必须选择视口可见面积最大的真实抽屉，避免把 140px 残留抽屉导出成旧数据。

用法: python3 export_prices.py
"""

import os
import asyncio
from datetime import datetime
from playwright.async_api import async_playwright

try:
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
except ImportError:
    print("正在安装 openpyxl...")
    os.system("pip install openpyxl")
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

CDP_URL = "http://127.0.0.1:9222"
OUTPUT_DIR = r"C:\Users\Administrator\Desktop\核价档案"

PRICE_MAP = {
    "波兰站": 55, "匈牙利站": 61, "立陶宛站": 61, "丹麦站": 84,
    "奥地利站": 73, "斯洛伐克站": 73, "德国站": 72, "捷克站": 72,
    "意大利站": 88, "西班牙站": 88, "葡萄牙站": 86, "斯洛文尼亚站": 84,
    "法国站": 81, "比利时站": 78, "荷兰站": 74, "罗马尼亚站": 92,
    "芬兰站": 132, "瑞典站": 115,
}

RED_FILL = PatternFill(start_color="FFCCCC", end_color="FFCCCC", fill_type="solid")
RED_FONT = Font(color="CC0000")
HEADER_FILL = PatternFill(start_color="F0F0F0", end_color="F0F0F0", fill_type="solid")
HEADER_FONT = Font(bold=True)
THIN_BORDER = Border(
    left=Side(style="thin", color="CCCCCC"),
    right=Side(style="thin", color="CCCCCC"),
    top=Side(style="thin", color="CCCCCC"),
    bottom=Side(style="thin", color="CCCCCC"),
)

HELPERS = r"""
function __visibleArea(el) {
  if (!el) return {w:0,h:0,area:0,rect:null};
  const r = el.getBoundingClientRect();
  const w = Math.max(0, Math.min(r.right, innerWidth) - Math.max(r.left, 0));
  const h = Math.max(0, Math.min(r.bottom, innerHeight) - Math.max(r.top, 0));
  return {
    w: Math.round(w), h: Math.round(h), area: Math.round(w*h),
    rect: {left: Math.round(r.left), top: Math.round(r.top), right: Math.round(r.right), bottom: Math.round(r.bottom)}
  };
}
function __getVisibleDrawer(minW=300, minH=300) {
  const candidates = [...document.querySelectorAll('[class*="Drawer_content"]')]
    .filter(d => (d.textContent || '').includes('批量查看并确认申报价格'))
    .map(d => ({el:d, area:__visibleArea(d), check:d.checkVisibility ? d.checkVisibility() : true}))
    .filter(x => x.check && x.area.w >= minW && x.area.h >= minH)
    .sort((a,b) => b.area.area - a.area.area);
  return candidates.length ? candidates[0].el : null;
}
function __drawerState() {
  const list = [...document.querySelectorAll('[class*="Drawer_content"]')]
    .filter(d => (d.textContent || '').includes('批量查看并确认申报价格'))
    .map(d => ({area:__visibleArea(d), check:d.checkVisibility ? d.checkVisibility() : null, head:(d.innerText||'').slice(0,120).replace(/\s+/g,' ')}))
    .sort((a,b)=>b.area.area-a.area.area);
  return {viewport:{w:innerWidth,h:innerHeight}, drawers:list};
}
function __getScrollEl(drawer) {
  if (!drawer) return null;
  const all = [...drawer.querySelectorAll('*')];
  const scrollables = all
    .filter(el => el.scrollHeight > el.clientHeight + 10 && el.clientHeight > 100)
    .map(el => ({el, span: el.scrollHeight - el.clientHeight, clientHeight: el.clientHeight}))
    .sort((a,b) => b.span - a.span);
  return scrollables.length ? scrollables[0].el : null;
}
function __getMainTable(drawer) {
  const tables = [...drawer.querySelectorAll('table')];
  return tables.find(t => t.querySelectorAll('tbody tr').length > 0) || null;
}
function __parsePrice(text) {
  const s = String(text || '').replace(/[¥,\s]/g, '');
  const n = parseFloat(s);
  return Number.isFinite(n) ? n : NaN;
}
"""

async def eval_js(page, body, arg=None):
    expr = "async (arg) => {\n" + HELPERS + "\n" + body + "\n}"
    return await page.evaluate(expr, arg)

async def drawer_info(page):
    return await eval_js(page, r"""
      const drawer = __getVisibleDrawer();
      const state = __drawerState();
      if (!drawer) return {ok:false, state};
      const text = drawer.innerText || '';
      const m = text.match(/SKC信息\((\d+)\)/);
      const submit = text.match(/全部提交\((\d+)项\)/);
      const sc = __getScrollEl(drawer);
      return {
        ok:true,
        state,
        total: m ? parseInt(m[1], 10) : (submit ? parseInt(submit[1], 10) : -1),
        scroll: sc ? {ch:sc.clientHeight, sh:sc.scrollHeight, st:sc.scrollTop, max:sc.scrollHeight-sc.clientHeight} : null
      };
    """)

async def reset_scroll(page):
    return await eval_js(page, r"""
      const drawer = __getVisibleDrawer();
      const sc = __getScrollEl(drawer);
      if (!drawer) return {ok:false, reason:'no_drawer'};
      if (!sc) return {ok:false, reason:'no_scroll'};
      sc.scrollTop = 0;
      sc.dispatchEvent(new Event('scroll', {bubbles:true}));
      return {ok:true, top:sc.scrollTop, ch:sc.clientHeight, sh:sc.scrollHeight};
    """)

async def scroll_one_screen(page):
    return await eval_js(page, r"""
      const drawer = __getVisibleDrawer();
      const sc = __getScrollEl(drawer);
      if (!drawer) return {status:'no_drawer'};
      if (!sc) return {status:'no_scroll'};
      const before = sc.scrollTop;
      const rem = sc.scrollHeight - sc.scrollTop - sc.clientHeight;
      if (rem <= 50) return {status:'at_bottom', before, after:sc.scrollTop, rem, ch:sc.clientHeight, sh:sc.scrollHeight};
      sc.scrollTop += sc.clientHeight;
      sc.dispatchEvent(new Event('scroll', {bubbles:true}));
      return {status:'scrolled', before, after:sc.scrollTop, rem, ch:sc.clientHeight, sh:sc.scrollHeight};
    """)

async def scrape_visible_rows(page):
    return await eval_js(page, r"""
      const priceMap = arg.priceMap;
      const drawer = __getVisibleDrawer();
      if (!drawer) return {ok:false, reason:'no_drawer', rows:[]};
      const table = __getMainTable(drawer);
      if (!table) return {ok:false, reason:'no_table', rows:[]};

      const result = [];
      const rows = [...table.querySelectorAll('tbody tr')];
      for (const row of rows) {
        const tds = row.querySelectorAll('td');
        const rowspan = tds[0] ? tds[0].getAttribute('rowspan') : null;
        if (!rowspan || tds.length < 10) continue;

        const col1 = (tds[1]?.innerText || '').trim();
        const site = (tds[3]?.innerText || '').trim();
        const skcMatch = col1.match(/SKC[：:](\d+)/);
        const skc = skcMatch ? skcMatch[1] : '';
        if (!skc || !site) continue;

        const origPrice = __parsePrice(tds[6]?.innerText || '');
        const adjustedPrice = __parsePrice(tds[7]?.innerText || '');
        const opInput = tds[8]?.querySelector('input[data-testid="beast-core-select-htmlInput"]');
        const input = tds[9]?.querySelector('input[data-testid="beast-core-inputNumber-htmlInput"]');
        const newPrice = input ? __parsePrice(input.value) : NaN;
        const threshold = priceMap[site];
        if (threshold === undefined) continue;

        result.push({
          skc,
          site,
          operation: opInput ? (opInput.value || '') : '',
          orig_price: Number.isFinite(origPrice) ? origPrice : '',
          adjusted_price: Number.isFinite(adjustedPrice) ? adjustedPrice : '',
          new_price: Number.isFinite(newPrice) ? newPrice : '',
          input_disabled: input ? !!input.disabled : true,
          threshold,
        });
      }
      return {ok:true, rows:result};
    """, {"priceMap": PRICE_MAP})

async def collect_all_rows(page, expected_total):
    info = await reset_scroll(page)
    if not info.get("ok"):
        raise RuntimeError(f"找不到真实可见抽屉滚动容器: {info}")
    await asyncio.sleep(0.3)

    all_rows = []
    seen = set()
    rounds = 0
    stable_bottom_reads = 0

    while True:
        rounds += 1
        data = await scrape_visible_rows(page)
        if not data.get("ok"):
            raise RuntimeError(f"采集失败: {data}")
        before_count = len(all_rows)
        for r in data["rows"]:
            key = f"{r['skc']}@{r['site']}"
            if key not in seen:
                seen.add(key)
                all_rows.append(r)
        if rounds % 10 == 0 or len(all_rows) != before_count:
            print(f"  扫描 {rounds} 屏: 已采集 {len(all_rows)}/{expected_total}")

        scroll = await scroll_one_screen(page)
        await asyncio.sleep(0.15)
        if scroll.get("status") in ("at_bottom", "no_scroll", "no_drawer"):
            # 底部再连续采两次，避免虚拟列表最后一屏延迟。
            stable_bottom_reads += 1
            if stable_bottom_reads >= 2:
                break
        else:
            stable_bottom_reads = 0

        if rounds > 300:
            raise RuntimeError("采集超过 300 屏仍未结束，疑似滚动容器异常")

    return all_rows, rounds

def unique_output_path(row_count, total_count):
    """生成不覆盖旧文件的导出路径，文件名备注数量。"""
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    date_str = datetime.now().strftime("%Y%m%d")
    count = total_count if isinstance(total_count, int) and total_count > 0 else row_count
    base = f"核价_{date_str}_{count}项"
    first = os.path.join(OUTPUT_DIR, base + ".xlsx")
    if not os.path.exists(first):
        return first

    # 同一天同数量多次导出时，加时分秒，仍不覆盖。
    time_str = datetime.now().strftime("%H%M%S")
    timed = os.path.join(OUTPUT_DIR, f"{base}_{time_str}.xlsx")
    if not os.path.exists(timed):
        return timed

    # 极端情况下同一秒重复导出，再加序号。
    idx = 2
    while True:
        candidate = os.path.join(OUTPUT_DIR, f"{base}_{time_str}_{idx}.xlsx")
        if not os.path.exists(candidate):
            return candidate
        idx += 1


def write_xlsx(rows, total_count):
    xlsx_path = unique_output_path(len(rows), total_count)

    wb = Workbook()
    ws = wb.active
    ws.title = "核价结果"

    headers = ["SKC", "站点", "操作", "原申报价格(CNY)", "调整后申报价格(CNY)", "新申报价格(CNY)", "核价价格", "是否通过", "输入框禁用"]
    for col, h in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=h)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.border = THIN_BORDER
        cell.alignment = Alignment(horizontal="center")

    passed = 0
    failed = 0
    for row_idx, r in enumerate(rows, 2):
        # 是否通过：用“调整后申报价格(CNY)”与“核价价格”比较。
        # 不用“新申报价格/申报价格”判断通过；新申报价格只是本次填价值。
        adjusted = r.get("adjusted_price", "")
        np = r["new_price"]
        th = r["threshold"]
        ok = adjusted != "" and th is not None and adjusted >= th
        if ok:
            passed += 1
        else:
            failed += 1
        values = [
            r["skc"],
            r["site"],
            r.get("operation", ""),
            r.get("orig_price", ""),
            adjusted,
            round(np, 2) if np != "" else "",
            th,
            "通过" if ok else "未通过",
            "是" if r.get("input_disabled") else "否",
        ]
        for col, v in enumerate(values, 1):
            cell = ws.cell(row=row_idx, column=col, value=v)
            cell.border = THIN_BORDER
            cell.alignment = Alignment(horizontal="center")
            if not ok:
                cell.fill = RED_FILL
                cell.font = RED_FONT

    widths = [16, 14, 22, 18, 22, 20, 14, 12, 12]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = w

    ws.freeze_panes = "A2"
    wb.save(xlsx_path)
    return xlsx_path, passed, failed

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.connect_over_cdp(CDP_URL)
        page = None
        for ctx in browser.contexts:
            for pg in ctx.pages:
                if "agentseller.temu.com/newon/product-select" in pg.url or "newon" in pg.url:
                    page = pg
                    break
            if page:
                break
        if not page:
            raise RuntimeError("找不到 Temu newon 页面")

        await page.bring_to_front()
        print(f"页面: {page.url}")

        info = await drawer_info(page)
        print(f"抽屉状态: {info.get('state')}")
        if not info.get("ok"):
            raise RuntimeError("没有真实可见抽屉，先运行 hengjia.py 打开并填价")
        total_count = info.get("total", -1)
        scroll = info.get("scroll")
        print(f"总数: {total_count} 项")
        print(f"滚动容器: 可视={scroll['ch']}px  总高={scroll['sh']}px  当前={scroll['st']}px")

        rows, rounds = await collect_all_rows(page, total_count)
        print(f"\n采集完成: {len(rows)}/{total_count} 行, 扫描 {rounds} 屏")
        if total_count != -1 and len(rows) != total_count:
            print(f"警告: 采集行数与 SKC信息 不一致: {len(rows)} != {total_count}")
        if not rows:
            print("无数据")
            return

        xlsx_path, passed, failed = write_xlsx(rows, total_count)
        print(f"XLSX: {xlsx_path}")
        print(f"通过: {passed}  未通过: {failed}（红色标注）")
        print("\n完成！")

if __name__ == "__main__":
    asyncio.run(main())
