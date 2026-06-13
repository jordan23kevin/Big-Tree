"""
核价独立脚本 — Hermes 版 v4.1
工业级可视判断：DOM存在 != 抽屉真实打开。
完整闭环：全选 → 批量查看 → 核价/填价 → 全部提交→确认 → 验证 → 下一页循环。

用法: cd E:\Hermes\项目\核价 && python3 hengjia.py
前置: Edge CDP 9222 已开，已登录 Temu 商家中心

v4.1 (2026-06-13):
  - 新增 --no-submit 安全模式（不提交、不关抽屉、不翻页）
  - 修复价格表 17站（以 价格表.md 为准）
  - 验证失败页可单独重跑（run_page.py）
"""

import asyncio
import json
import os
import sys
import time
from playwright.async_api import async_playwright
from pathlib import Path

# ===== 价格表（以 E:\Hermes\项目\核价\价格表.md 为准）=====
PRICE_MAP = {
    "波兰站": 55, "匈牙利站": 61, "立陶宛站": 61,
    "斯洛伐克站": 65, "奥地利站": 65,
    "德国站": 73, "捷克站": 74,
    "荷兰站": 77, "西班牙站": 89, "比利时站": 90, "法国站": 90,
    "丹麦站": 95, "斯洛文尼亚站": 95, "葡萄牙站": 98,
    "罗马尼亚站": 108, "瑞典站": 147, "芬兰站": 176,
}

CDP_URL = "http://127.0.0.1:9222"
STATE_FILE = os.path.join(os.path.dirname(__file__), "hengjia_state.json")

# JS helpers: operate only on truly visible drawer.
DRAWER_HELPERS = r"""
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
function __isActuallyVisible(el, minW=300, minH=300) {
  if (!el) return false;
  const textOk = (el.textContent || '').includes('批量查看并确认申报价格');
  const checkOk = el.checkVisibility ? el.checkVisibility() : true;
  const a = __visibleArea(el);
  return textOk && checkOk && a.w >= minW && a.h >= minH;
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
    .map(d => ({check:d.checkVisibility ? d.checkVisibility() : null, area:__visibleArea(d), head:(d.innerText||'').slice(0,120).replace(/\s+/g,' ')}))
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
function __dispatchRealClick(el) {
  if (!el) return false;
  el.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true, view:window, button:0}));
  el.dispatchEvent(new MouseEvent('mouseup', {bubbles:true, cancelable:true, view:window, button:0}));
  el.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, view:window, button:0}));
  return true;
}
"""


class HengjiaEngine:
    def __init__(self, page):
        self.page = page
        self.checked_skus = []
        self.priced_skus = []

    def clear_state(self):
        self.checked_skus = []
        self.priced_skus = []
        print("[状态] 已清除")

    async def _eval(self, body, arg=None):
        expression = "async (arg) => {\n" + DRAWER_HELPERS + "\n" + body + "\n}"
        return await self.page.evaluate(expression, arg)

    # ---------- 抽屉 ----------
    async def drawer_state(self):
        return await self._eval("return __drawerState();")

    async def _find_drawer(self):
        st = await self.drawer_state()
        if not st.get("drawers"):
            return False
        a = st["drawers"][0]["area"]
        return a["w"] >= 300 and a["h"] >= 300

    async def ensure_drawer_open(self):
        """Open real visible drawer. Returns True when drawer is truly open."""
        await self.page.bring_to_front()
        for attempt in range(2):
            st = await self.drawer_state()
            top = st.get("drawers", [{}])[0] if st.get("drawers") else None
            if top and top.get("area", {}).get("w", 0) >= 1000:
                print(f"[抽屉] 已真实打开 visible={top['area']}")
                return True
            print(f"[抽屉] 未真实打开，尝试点击主按钮 attempt={attempt+1}; state={top}")
            clicked = await self._eval(r"""
  const buttons = [...document.querySelectorAll('button')]
    .filter(b => (b.innerText || '').trim() === '批量查看并确认申报价格' && !b.disabled);
  for (const b of buttons) {
    const a = __visibleArea(b);
    const r = b.getBoundingClientRect();
    if (a.w > 50 && a.h > 10 && r.left >= 0 && r.left < innerWidth && r.top >= 0 && r.top < innerHeight) {
      b.scrollIntoView({block:'center', inline:'center', behavior:'instant'});
      __dispatchRealClick(b);
      return {clicked:true, area:a, text:b.innerText};
    }
  }
  return {clicked:false, count:buttons.length};
""")
            print(f"[抽屉] 点击结果: {clicked}")
            for i in range(30):
                await asyncio.sleep(0.3)
                st = await self.drawer_state()
                top = st.get("drawers", [{}])[0] if st.get("drawers") else None
                w = top.get("area", {}).get("w", 0) if top else 0
                if w >= 1000:
                    print(f"[抽屉] 打开成功 visible={top['area']} poll={i}")
                    return True
        return False

    async def wait_drawer_close(self, timeout_sec=10):
        """Wait for drawer to close (visibleW < 300). Force close if timeout."""
        for i in range(int(timeout_sec / 0.3)):
            await asyncio.sleep(0.3)
            st = await self.drawer_state()
            top = st.get("drawers", [{}])[0] if st.get("drawers") else None
            w = top.get("area", {}).get("w", 0) if top else 0
            if w < 300:
                print(f"[抽屉] 已自动关闭 visibleW={w}")
                return True
        # Timeout — force close
        print("[抽屉] 超时未关闭，强制退出")
        forced = await self._eval(r"""
  // Try close button first, then cancel, then mask.
  const drawer = [...document.querySelectorAll('[class*="Drawer_content"]')]
    .filter(d => (d.textContent || '').includes('批量查看并确认申报价格'))
    .sort((a,b) => __visibleArea(b).area - __visibleArea(a).area)[0];
  if (!drawer) return {closed:true, reason:'no_drawer'};
  // 1) Try close button (X)
  const closeBtns = [...drawer.querySelectorAll('button')]
    .filter(b => (b.innerText || '').trim() === '' && b.querySelector('svg'));
  if (closeBtns.length) { __dispatchRealClick(closeBtns[0]); await new Promise(r=>setTimeout(r,500)); return {closed:true, reason:'close_btn'}; }
  // 2) Try 取消 button inside drawer
  const cancelBtns = [...document.querySelectorAll('button')]
    .filter(b => (b.innerText||'').trim() === '取消' && !b.disabled && __visibleArea(b).area>0);
  if (cancelBtns.length) { __dispatchRealClick(cancelBtns[0]); await new Promise(r=>setTimeout(r,500)); return {closed:true, reason:'cancel_btn'}; }
  return {closed:false};
""")
        print(f"[抽屉] 强制退出结果: {forced}")
        await asyncio.sleep(0.5)
        return forced.get("closed", False)

    # ---------- 滚动 ----------
    async def _reset_scroll(self):
        await self._eval(r"""
  const drawer = __getVisibleDrawer();
  const sc = __getScrollEl(drawer);
  if (sc) {
    sc.scrollTop = 0;
    sc.dispatchEvent(new Event('scroll', {bubbles:true}));
  }
""")
        await asyncio.sleep(0.2)

    async def _scroll_one_screen(self):
        return await self._eval(r"""
  const drawer = __getVisibleDrawer();
  const sc = __getScrollEl(drawer);
  if (!drawer) return {status:'no_drawer'};
  if (!sc) return {status:'no_scroll'};
  const before = sc.scrollTop;
  const rem = sc.scrollHeight - sc.scrollTop - sc.clientHeight;
  if (rem <= 50) return {status:'at_bottom', before, after: sc.scrollTop, rem};
  sc.scrollTop += sc.clientHeight;
  sc.dispatchEvent(new Event('scroll', {bubbles:true}));
  return {status:'scrolled', before, after: sc.scrollTop, rem, step: sc.clientHeight};
""")

    # ---------- 核价 4 步 ----------
    async def check_prices(self):
        print("\n===== ① 核价检查 =====")
        start = time.time()
        if not await self.ensure_drawer_open():
            print("错误: 抽屉未真实打开")
            return False

        await self._reset_scroll()
        processed = set()
        checked_new = 0
        total_rows = 0
        rounds = 0

        while True:
            rounds += 1
            r = await self._eval(r"""
  const priceMap = arg.priceMap;
  const processed = arg.processed;
  const procSet = Object.create(null);
  for (const k of processed) procSet[k] = true;

  const drawer = __getVisibleDrawer();
  if (!drawer) return {ok:false, reason:'no_visible_drawer', state:__drawerState()};
  const table = __getMainTable(drawer);
  if (!table) return {ok:false, reason:'no_table'};

  const rows = [...table.querySelectorAll('tbody tr')];
  const seen = [];
  const selected = [];
  const newlySelected = [];
  const failed = [];

  for (const row of rows) {
    const tds = row.querySelectorAll('td');
    if (tds.length < 8 || !tds[0].getAttribute('rowspan')) continue;

    const site = (tds[3]?.innerText || '').trim();
    const adjustPrice = __parsePrice(tds[7]?.innerText || '');
    const col1 = (tds[1]?.innerText || '').trim();
    const m = col1.match(/SKC[：:](\d+)/);
    const skc = m ? m[1] : '';
    const key = skc + '@' + site;
    if (!site || !skc || !Number.isFinite(adjustPrice) || priceMap[site] === undefined) continue;
    if (procSet[key]) continue;
    procSet[key] = true;
    seen.push(key);

    if (adjustPrice < priceMap[site]) {
      const cb = tds[0].querySelector('input[type=checkbox]');
      const label = cb?.closest('label') || tds[0].querySelector('label');
      let before = (label?.getAttribute('data-checked') === 'true') || !!cb?.checked;
      if (!before && label) {
        __dispatchRealClick(label);
        await new Promise(r => setTimeout(r, 50));
      }
      let after = (label?.getAttribute('data-checked') === 'true') || !!cb?.checked;
      if (!after && label) {
        __dispatchRealClick(label);
        await new Promise(r => setTimeout(r, 80));
        after = (label.getAttribute('data-checked') === 'true') || !!cb?.checked;
      }
      if (after) {
        selected.push(key);
        if (!before) newlySelected.push(key);
      } else {
        failed.push(key);
      }
    }
  }

  const head = (drawer.innerText || '').match(/批量设置：\s*(\d+)/);
  return {ok:true, seen, selected, newlySelected, failed, batchCount: head ? head[1] : null};
""", {"priceMap": PRICE_MAP, "processed": list(processed)})

            if not r.get("ok"):
                print(f"  扫描出错: {r.get('reason')} {r.get('state', '')}")
                return False

            for key in r.get("seen", []):
                processed.add(key)
            total_rows = len(processed)

            for key in r.get("selected", []):
                if key not in self.checked_skus:
                    self.checked_skus.append(key)
            checked_new += len(r.get("newlySelected", []))
            self._save_state()

            if r.get("failed"):
                print(f"  警告: 本屏 {len(r['failed'])} 项勾选失败")

            scroll = await self._scroll_one_screen()
            if scroll.get("status") in ("at_bottom", "no_scroll", "no_drawer"):
                break
            await asyncio.sleep(0.12)

        elapsed = int(time.time() - start)
        print(f"  核价完成 ({elapsed}s) 屏数={rounds} 扫描={total_rows} 勾选总={len(self.checked_skus)} 新勾选={checked_new}")
        return True

    async def adjust_price(self):
        print("\n===== ② 调整报价 =====")
        if not await self.ensure_drawer_open():
            print("错误: 抽屉未真实打开")
            return False

        result = await self._eval(r"""
  const drawer = __getVisibleDrawer();
  if (!drawer) return {ok:false, reason:'no_visible_drawer'};
  const input = [...drawer.querySelectorAll('input[data-testid="beast-core-select-htmlInput"]')]
    .find(i => !i.closest('table') && !i.closest('tbody') && !i.closest('tr'));
  if (!input) return {ok:false, reason:'no_batch_select'};
  const value = (input.value || '').trim();
  if (value === '重新调整报价') return {ok:true, reason:'already_set', value};

  const cell = input.closest('[class*="IPT_inputBlockCell"]') || input.closest('[class*="ST_outerWrapper"]') || input.parentElement;
  cell.scrollIntoView({block:'center', inline:'center', behavior:'instant'});
  __dispatchRealClick(cell);
  await new Promise(r => setTimeout(r, 300));
  const opts = [...document.querySelectorAll('li, [role=option], [class*=option], [class*=Option]')]
    .filter(el => {
      const t = (el.innerText || '').trim();
      const a = __visibleArea(el);
      return a.w > 10 && a.h > 10 && t === '重新调整报价';
    });
  if (!opts.length) {
    const visibleTexts = [...document.querySelectorAll('li, [role=option]')]
      .map(el => ({t:(el.innerText||'').trim(), a:__visibleArea(el)}))
      .filter(x => x.t && x.a.w > 10 && x.a.h > 10)
      .slice(0,20);
    return {ok:false, reason:'option_not_found', value, visibleTexts};
  }
  __dispatchRealClick(opts[0]);
  await new Promise(r => setTimeout(r, 300));
  return {ok:true, reason:'selected', value:(input.value||'').trim()};
""")
        print(f"  结果: {result}")
        return bool(result.get("ok"))

    async def click_fill(self):
        print("\n===== ③ 点击填写 =====")
        await asyncio.sleep(0.5)
        for attempt in range(8):
            result = await self._eval(r"""
  const drawer = __getVisibleDrawer();
  if (!drawer) return {ok:false, reason:'no_visible_drawer'};
  const head = (drawer.innerText || '').match(/批量设置：\s*(\d+)/);
  const btn = [...drawer.querySelectorAll('button')]
    .find(b => (b.innerText || '').trim() === '填写');
  if (!btn) return {ok:false, reason:'no_button', batchCount: head ? head[1] : null};
  const area = __visibleArea(btn);
  if (btn.disabled) return {ok:false, reason:'disabled', batchCount: head ? head[1] : null, area};
  btn.scrollIntoView({block:'center', inline:'center', behavior:'instant'});
  __dispatchRealClick(btn);
  return {ok:true, reason:'clicked', batchCount: head ? head[1] : null, area};
""")
            print(f"  尝试{attempt+1}: {result}")
            if result.get("ok"):
                await asyncio.sleep(0.6)
                return True
            await asyncio.sleep(0.5)
        return False

    async def fill_prices(self):
        print("\n===== ④ 批量填价 =====")
        start = time.time()
        if not self.checked_skus:
            print("  没有需要填价的项目")
            return True

        to_fill = [sk for sk in self.checked_skus if sk not in self.priced_skus]
        print(f"  待填价: {len(to_fill)}/{len(self.checked_skus)}")
        if not to_fill:
            print("  全部已填过")
            return True

        await self._reset_scroll()
        fill_set = {sk: True for sk in to_fill}
        filled_keys = set()
        rounds = 0

        while True:
            rounds += 1
            r = await self._eval(r"""
  const fillSet = arg.fillSet;
  const drawer = __getVisibleDrawer();
  if (!drawer) return {ok:false, reason:'no_visible_drawer'};
  const table = __getMainTable(drawer);
  if (!table) return {ok:false, reason:'no_table'};
  const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, 'value').set;
  const rows = [...table.querySelectorAll('tbody tr')];
  const filled = [];
  const skippedDisabled = [];

  for (const row of rows) {
    const tds = row.querySelectorAll('td');
    if (tds.length < 10 || !tds[0].getAttribute('rowspan')) continue;
    const col1 = (tds[1]?.innerText || '').trim();
    const site = (tds[3]?.innerText || '').trim();
    const m = col1.match(/SKC[：:](\d+)/);
    const skc = m ? m[1] : '';
    const key = skc + '@' + site;
    if (!skc || !fillSet[key]) continue;

    const origPrice = __parsePrice(tds[6]?.innerText || '');
    if (!Number.isFinite(origPrice) || origPrice <= 1) continue;
    const newPrice = Math.round((origPrice - 1) * 100) / 100;
    const input = tds[9]?.querySelector('input[data-testid="beast-core-inputNumber-htmlInput"]');
    if (!input) continue;
    if (input.disabled) {
      skippedDisabled.push(key);
      continue;
    }
    const cur = parseFloat(input.value);
    if (Number.isFinite(cur) && Math.abs(cur - newPrice) < 0.001) {
      filled.push(key);
      continue;
    }
    setter.call(input, String(newPrice));
    input.dispatchEvent(new Event('input', {bubbles:true}));
    input.dispatchEvent(new Event('change', {bubbles:true}));
    input.dispatchEvent(new Event('blur', {bubbles:true}));
    filled.push(key);
  }
  return {ok:true, filled, skippedDisabled};
""", {"fillSet": fill_set})
            if not r.get("ok"):
                print(f"  填价出错: {r.get('reason')}")
                return False
            for key in r.get("filled", []):
                filled_keys.add(key)
            if r.get("skippedDisabled"):
                print(f"  本屏输入框仍禁用: {len(r['skippedDisabled'])} 项")

            scroll = await self._scroll_one_screen()
            if scroll.get("status") in ("at_bottom", "no_scroll", "no_drawer"):
                break
            await asyncio.sleep(0.12)

        for key in filled_keys:
            if key not in self.priced_skus:
                self.priced_skus.append(key)
        self._save_state()

        elapsed = int(time.time() - start)
        print(f"  填价完成 ({elapsed}s) 屏数={rounds} 填了 {len(filled_keys)} 条  总计 {len(self.priced_skus)}")
        missing = [k for k in to_fill if k not in filled_keys]
        if missing:
            print(f"  警告: 有 {len(missing)} 条未确认填价")
        return len(filled_keys) > 0 or len(to_fill) == 0

    # ---------- 新：提交 ----------
    async def submit_all(self):
        """点击当前抽屉底部的"全部提交(N项)"按钮。"""
        print("\n===== ⑤ 全部提交 =====")
        await self.page.bring_to_front()
        result = await self._eval(r"""
  const drawer = __getVisibleDrawer();
  if (!drawer) return {ok:false, reason:'no_visible_drawer'};
  const head = (drawer.innerText || '').match(/SKC信息\((\d+)\)/);
  const count = head ? parseInt(head[1]) : 0;
  const btns = [...document.querySelectorAll('button')]
    .filter(b => {
      const t = (b.innerText || '').trim();
      return t.includes('全部提交') && !b.disabled && __visibleArea(b).area > 0;
    });
  // Prefer button matching current drawer count
  const exact = btns.find(b => (b.innerText || '').includes('(' + count + '项)'));
  const btn = exact || btns[0];
  if (!btn) return {ok:false, reason:'no_submit_btn', count};
  const r = btn.getBoundingClientRect();
  btn.scrollIntoView({block:'center', inline:'center', behavior:'instant'});
  __dispatchRealClick(btn);
  return {ok:true, text:(btn.innerText||'').trim(), count, left:Math.round(r.left), top:Math.round(r.top)};
""")
        print(f"  结果: {result}")
        return bool(result.get("ok"))

    async def confirm_submit(self):
        """点击确认弹窗的"确认"按钮。"""
        print("\n===== ⑥ 确认提交 =====")
        await asyncio.sleep(1)
        for attempt in range(8):
            result = await self._eval(r"""
  const btns = [...document.querySelectorAll('button')]
    .filter(b => (b.innerText || '').trim() === '确认' && !b.disabled && __visibleArea(b).area > 0)
    .sort((a,b) => __visibleArea(b).area - __visibleArea(a).area);
  if (!btns.length) return {ok:false, reason:'no_confirm_btn'};
  const r = btns[0].getBoundingClientRect();
  __dispatchRealClick(btns[0]);
  return {ok:true, left:Math.round(r.left), top:Math.round(r.top)};
""")
            if result.get("ok"):
                print(f"  结果: {result}")
                await asyncio.sleep(0.5)
                return True
            await asyncio.sleep(0.5)
        print(f"  确认失败: {result}")
        return False

    # ---------- 新：验证 ----------
    async def verify_page(self):
        """提交后重新全选，检查批量查看是否禁用 = 本页核价完成。"""
        print("\n===== ⑦ 验证本页 =====")
        await self.page.bring_to_front()
        await asyncio.sleep(1.5)  # Wait for React state to settle after submit

        # Re-select all - try multiple times if needed
        for sel_try in range(3):
            select_r = await self._eval(r"""
  const checkbox = document.querySelector('thead input[type=checkbox]') ||
                   document.querySelector('th input[type=checkbox]') ||
                   document.querySelector('[class*="TB_outerWrapper"] input[type=checkbox]');
  if (!checkbox) return {ok:false, reason:'no_select_all'};
  const label = checkbox.closest('label');
  if (label) {
    __dispatchRealClick(label);
    await new Promise(r => setTimeout(r, 200));
    return {ok:true, method:'label_click'};
  }
  // fallback
  if (!checkbox.checked) {
    __dispatchRealClick(checkbox);
    await new Promise(r => setTimeout(r, 200));
  }
  return {ok:true, method:'direct_click'};
""")
            print(f"  全选尝试{sel_try+1}: {select_r}")
            if select_r.get("ok"):
                break
            await asyncio.sleep(0.5)

        await asyncio.sleep(0.5)

        # Check if 批量查看 is disabled - poll a few times
        for check_try in range(6):
            check_r = await self._eval(r"""
  const btn = [...document.querySelectorAll('button')]
    .find(b => (b.innerText || '').trim() === '批量查看并确认申报价格');
  if (!btn) return {disabled:true, reason:'btn_not_found'};
  return {disabled:!!btn.disabled, text:btn.innerText, cls:(btn.className||'').toString().slice(0,60)};
""")
            print(f"  检查({check_try+1}/6): {check_r}")
            if check_r.get("disabled"):
                print("  ✅ 本页核价全部成功提交")
                return True
            await asyncio.sleep(1.0)

        print("  ❌ 本页有遗漏，需要重新核价")
        return False

    # ---------- 新：下一页 ----------
    async def next_page(self):
        """点击分页区下一页按钮，等待页码变化。"""
        print("\n===== ⑧ 下一页 =====")
        before = await self._eval(r"""
  const active = document.querySelector('li[class*="PGT_pagerItemActive"]');
  return {activeText: active ? (active.innerText||'').trim() : null, activeCls: active ? (active.className||'').toString() : null};
""")
        print(f"  当前页: {before}")

        click_r = await self._eval(r"""
  const next = [...document.querySelectorAll('li')]
    .find(li => (li.className || '').toString().includes('PGT_next') && !(li.className||'').includes('PGT_disabled'));
  if (!next) return {clicked:false, reason:'no_next'};
  __dispatchRealClick(next);
  if (next.querySelector('button')) __dispatchRealClick(next.querySelector('button'));
  return {clicked:true};
""")
        if not click_r.get("clicked"):
            print("  没有下一页，全部核价完成")
            return False

        print(f"  点击下一页: {click_r}")
        # Wait for page change: active page number changes
        for i in range(30):
            await asyncio.sleep(0.3)
            after = await self._eval(r"""
  const active = document.querySelector('li[class*="PGT_pagerItemActive"]');
  const loading = document.querySelector('#dPageLoading, .d-page-loading, .loading, .spinner, [class*=loading]');
  return {activeText: active ? (active.innerText||'').trim() : null, loading: !!loading};
""")
            if after.get("activeText") != before.get("activeText") and not after.get("loading"):
                print(f"  翻页到: {after['activeText']}")
                await asyncio.sleep(0.5)
                return True
        print("  翻页确认超时，但继续")
        await asyncio.sleep(0.5)
        return True

    def _save_state(self):
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump({"checked_skus": self.checked_skus, "priced_skus": self.priced_skus}, f, ensure_ascii=False, indent=2)


async def main(no_submit=False):
    mode = "仅核价检查，不提交" if no_submit else "完整自动闭环"
    print("=" * 50)
    print(f"Hermes 核价引擎 v4.0 — {mode}")
    print("=" * 50)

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
            ctx = browser.contexts[0] if browser.contexts else None
            page = ctx.pages[0] if ctx and ctx.pages else None
        if not page:
            print("错误: 无可用页面")
            return

        await page.bring_to_front()
        print(f"页面: {page.url}")
        engine = HengjiaEngine(page)
        engine.clear_state()

        page_number = 0
        max_pages = 999

        while page_number < max_pages:
            page_number += 1
            print(f"\n{'=' * 50}")
            print(f"第 {page_number} 页")
            print(f"{'=' * 50}")

            # ---- 全选 + 检查是否需核价 ----
            sel_r = await engine._eval(r"""
  const checkbox = document.querySelector('thead input[type=checkbox]') ||
                   document.querySelector('th input[type=checkbox]') ||
                   document.querySelector('[class*="TB_outerWrapper"] input[type=checkbox]');
  if (!checkbox) return {ok:false, reason:'no_select_all'};
  const label = checkbox.closest('label');
  if (label) { __dispatchRealClick(label); await new Promise(r => setTimeout(r, 200)); }
  else if (!checkbox.checked) { __dispatchRealClick(checkbox); await new Promise(r => setTimeout(r, 200)); }
  // check batch view button
  const btn = [...document.querySelectorAll('button')]
    .find(b => (b.innerText || '').trim() === '批量查看并确认申报价格');
  return {disabled: btn ? !!btn.disabled : null};
""")
            print(f"[全选] {sel_r}")

            if sel_r.get("disabled") is True:
                if no_submit:
                    print(f"\n🛑 --no-submit：本页已全部核过价（批量查看按钮禁用），停在当前页")
                    break
                # Check if there's a next page
                has_next = await engine._eval(r"""
  const next = [...document.querySelectorAll('li')]
    .find(li => (li.className || '').toString().includes('PGT_next') && !(li.className||'').includes('PGT_disabled'));
  return !!next;
""")
                if not has_next:
                    print("\n全部核价完成！")
                    break
                else:
                    # Go to next page
                    ok = await engine.next_page()
                    if not ok:
                        print("\n全部核价完成！")
                        break
                    continue

            # ---- 核价 4 步 ----
            engine.clear_state()
            ok = await engine.check_prices()
            if not ok:
                print("核价检查失败，终止")
                return
            if len(engine.checked_skus) == 0:
                print("本页没有低于核价的项目")
                if no_submit:
                    print("\n🛑 --no-submit 模式：本页没有需要核价的项目，已停止供爸爸检查")
                    break
                # Still need to verify
                ok = await engine.verify_page()
                if not ok:
                    print("验证失败，需要重试本页")
                    continue
                has_next = await engine.next_page()
                if not has_next:
                    print("\n全部核价完成！")
                    break
                continue

            ok = await engine.adjust_price()
            if not ok:
                print("调整报价失败，终止")
                return

            ok = await engine.click_fill()
            if not ok:
                print("点击填写失败，终止")
                return

            ok = await engine.fill_prices()
            if not ok:
                print("填价失败，终止")
                return

            # ---- 提交（no_submit 模式：核价填价完就停，爸爸检查）----
            if no_submit:
                print("\n🛑 --no-submit 模式：第 1 页核价填价完成，已停在提交前供爸爸检查")
                print("   ⚠️ 抽屉保持打开，爸爸直接在抽屉里检查价格")
                engine._save_state()
                print("\n✅ 核价完成（未提交、未关抽屉），爸爸可以检查价格了")
                print("   检查完如果没问题，告诉我继续或提交")
                break

            ok = await engine.submit_all()
            if not ok:
                print("提交失败，终止")
                return

            ok = await engine.confirm_submit()
            if not ok:
                print("确认提交失败，终止")
                return

            # ---- 等抽屉关闭 ----
            await engine.wait_drawer_close()

            # ---- 验证 ----
            page_done = await engine.verify_page()
            if not page_done:
                print(f"第 {page_number} 页验证未通过，重新核价")
                continue

            # ---- 下一页 ----
            has_next = await engine.next_page()
            if not has_next:
                print("\n全部核价完成！")
                break

        print(f"\n共处理 {page_number} 页")

if __name__ == "__main__":
    no_submit = "--no-submit" in sys.argv
    asyncio.run(main(no_submit=no_submit))
