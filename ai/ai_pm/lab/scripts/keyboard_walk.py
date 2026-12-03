#!/usr/bin/env python3
"""Ch 37：只用鍵盤走原型（Playwright 的 keyboard.press 模擬 Tab／Shift+Tab／Enter／Escape），記錄焦點。

  cd ai/ai_pm/lab
  uv run python scripts/keyboard_walk.py artifacts/prototype/index.html artifacts/prototype/states.html > /tmp/aipm/ch37/keyboard.txt
  uv run python scripts/keyboard_walk.py ... --json /tmp/aipm/ch37/keyboard.json      # 另存逐步紀錄

每個檔案做三件事：
1. 焦點順序：幾個代表畫面，從頁首按 Tab 直到焦點離開頁面（回到 body）＝走完一圈、沒有焦點陷阱；
   再從頁尾按 Shift+Tab 走回來。連按 60 次還沒走完一圈，或焦點連續 3 次停在同一個元素，就記成「疑似陷阱」。
   例外：原生日期／時間欄位裡 Tab 會依序走過欄位內部的分段（月／日／年、時／分／上下午），最後再停在月曆／時鐘圖示，
   同一個欄位最多連停 4 次不算陷阱。
2. 完整流程：只用 Tab／Enter 從輸入一句話走到「預約已建立」，記每一步焦點在哪、按了幾次鍵。
3. Escape：在輸入框與表單欄位上按 Escape，記錄畫面與焦點有沒有變。

每一步都量焦點元素和置頂橫幅（.banner，position: sticky）的重疊：
  「全遮」＝元素整個在橫幅底下（WCAG 2.2 SC 2.4.11 不通過）；「部分」＝被蓋住一部分（2.4.11 通過、AAA 的 2.4.12 不通過）。
視窗用 900x600（比截圖的 1100 矮，頁面才會捲動；遮擋只會在捲動時發生）。
這是 headless Chromium 的模擬：瀏覽器自己的介面（網址列等）不在 Tab 順序裡，真實瀏覽器的 Tab 會先經過它們。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

from playwright.sync_api import Page, sync_playwright

VIEWPORT = {"width": 900, "height": 600}
MAX_TABS = 60

ORDER_SCENARIOS = {
    "index": [("input", "case=P04"), ("proposal_P04", "case=P04&state=proposal"),
              ("proposal_P03", "case=P03&state=proposal"), ("backend_fail_K31", "case=K31&state=backend_fail")],
    "states": [("empty", "state=empty"), ("success_P04", "state=success&case=P04"),
               ("success_P03", "state=success&case=P03"), ("error_backend_fail", "state=error&error=backend_fail")],
}

FOCUS_JS = """
() => {
  const el = document.activeElement;
  if (!el || el === document.body || el === document.documentElement) return null;
  const r = el.getBoundingClientRect();
  const b = document.querySelector('.banner');
  const br = b ? b.getBoundingClientRect() : null;
  let cover = 'none';
  if (br && r.height > 0) {
    const top = Math.max(r.top, br.top), bottom = Math.min(r.bottom, br.bottom);
    if (bottom > top && r.left < br.right && r.right > br.left) {
      cover = (r.top >= br.top && r.bottom <= br.bottom) ? 'full' : 'partial';
    }
  }
  let name = el.getAttribute('aria-label') || '';
  if (!name && el.labels && el.labels.length) name = el.labels[0].textContent;
  if (!name && el.id) { const l = document.querySelector(`label[for="${el.id}"]`); if (l) name = l.textContent; }
  if (!name) name = el.textContent || el.value || '';
  name = name.replace(/\\s+/g, ' ').trim().slice(0, 40);
  const cs = getComputedStyle(el);
  const fv = el.matches(':focus-visible');
  return {
    tag: el.tagName.toLowerCase() + (el.type && el.tagName !== 'BUTTON' ? '[' + el.type + ']' : ''),
    id: el.id || '', name: name, top: Math.round(r.top), bottom: Math.round(r.bottom),
    banner_bottom: br ? Math.round(br.bottom) : null, cover: cover, focus_visible: fv,
    outline: fv ? cs.outlineStyle + ' ' + cs.outlineWidth + ' ' + cs.outlineColor : '',
    in_switcher: !!el.closest('.switcher'), scroll_y: Math.round(window.scrollY)
  };
}
"""

DOM_JS = "() => document.getElementById('app').innerHTML.length + ':' + (document.activeElement && document.activeElement.id)"

RESULT_JS = """
() => {
  const ok = document.querySelector('[role=status] h2');
  if (ok) return '畫面出現「' + ok.textContent + '」';
  const note = document.querySelector('#app .proto-note');
  if (note) return '沒有出現預約已建立；畫面只剩原型說明「' + note.textContent + '」，焦點在 ' + (document.activeElement === document.body ? 'body' : document.activeElement.tagName);
  const errs = [...document.querySelectorAll('.field-error')].map(e => e.textContent).filter(Boolean);
  const vals = [...document.querySelectorAll('form.booking select, form.booking input')].map(e => e.id + '=' + e.value);
  return '沒有出現預約已建立；表單 ' + vals.join(' ') + (errs.length ? '；錯誤訊息「' + errs.join(' ') + '」' : '');
}
"""


def key_of(f: dict | None) -> str:
    return "body" if f is None else f"{f['tag']}#{f['id']}|{f['name']}"


def fmt(i: int, f: dict | None) -> str:
    if f is None:
        return f"  {i:2d}  （離開頁面，回到 body）"
    where = "切換器" if f["in_switcher"] else "產品"
    cov = {"none": "", "partial": "  ← 部分被橫幅蓋住", "full": "  ← 整個被橫幅蓋住"}[f["cover"]]
    ring = f"  外框 {f['outline']}" if f["focus_visible"] else "  （沒有 :focus-visible）"
    return f"  {i:2d}  [{where}] {f['tag']}{'#' + f['id'] if f['id'] else ''}「{f['name']}」 y={f['top']}..{f['bottom']}{ring}{cov}"


def walk(page: Page, key: str) -> tuple[list, str]:
    seq: list = []
    same = 0
    for _ in range(MAX_TABS):
        page.keyboard.press(key)
        f = page.evaluate(FOCUS_JS)
        if seq and f is not None and seq[-1] is not None and key_of(f) == key_of(seq[-1]):
            same += 1
            segmented = f["tag"] in ("input[date]", "input[time]")
            if same >= (4 if segmented else 2):
                seq.append(f)
                return seq, "疑似陷阱：焦點停在同一個元素"
        else:
            same = 0
        seq.append(f)
        if f is None:
            return seq, "走完一圈，沒有焦點陷阱"
    return seq, f"疑似陷阱：連按 {MAX_TABS} 次還沒離開頁面"


def press(page: Page, key: str, log: list, note: str, wait: int = 0) -> dict | None:
    page.keyboard.press(key)
    if wait:
        page.wait_for_timeout(wait)
    f = page.evaluate(FOCUS_JS)
    log.append({"key": key, "note": note, "focus": f})
    return f


def tab_until(page: Page, log: list, pred, note: str) -> dict | None:
    for _ in range(MAX_TABS):
        f = press(page, "Tab", log, note)
        if f and pred(f):
            return f
    raise AssertionError(f"按了 {MAX_TABS} 次 Tab 還找不到：{note}")


def k31_form(page: Page, log: list, submit: str) -> None:
    """後端驗證失敗後的表單：選房間、填 09:00–10:00、3 人，送出。時間欄位打字會自動跳到下一個分段。"""
    tab_until(page, log, lambda f: f["tag"].startswith("select") and not f["in_switcher"], "Tab 到表單的房間")
    press(page, "ArrowDown", log, "方向鍵選房間")
    log[-1]["note"] += "，值「" + page.evaluate("() => document.activeElement.value") + "」"
    page.keyboard.type("Tok")   # 打字跳到開頭相符的選項
    log[-1]["note"] += "；再打字 Tok，值「" + page.evaluate("() => document.activeElement.value") + "」"
    tab_until(page, log, lambda f: f["id"].endswith("-start"), "Tab 到開始時間")
    page.keyboard.type("0900AM")
    tab_until(page, log, lambda f: f["id"].endswith("-end"), "Tab 到結束時間")
    page.keyboard.type("1000AM")
    tab_until(page, log, lambda f: f["id"].endswith("-att"), "Tab 到人數")
    page.keyboard.type("3")
    tab_until(page, log, lambda f: f["name"].startswith(submit), f"Tab 到{submit}")
    press(page, "Enter", log, "Enter 送出表單", wait=200)


def finish(page: Page, log: list) -> list:
    log.append({"key": "", "note": "結果", "result": page.evaluate(RESULT_JS)})
    return log


def flows(kind: str, page: Page, uri: str) -> list[tuple[str, list]]:
    out = []
    if kind == "index":
        page.goto(f"{uri}?case=P04&delay=300")
        log: list = []
        tab_until(page, log, lambda f: f["id"] == "nl-input", "Tab 到輸入框")
        press(page, "Enter", log, "Enter 送出", wait=800)
        tab_until(page, log, lambda f: f["name"] == "確認預約", "Tab 到確認預約")
        press(page, "Enter", log, "Enter 確認", wait=200)
        out.append(("flow_P04：輸入→提案→確認", finish(page, log)))

        page.goto(f"{uri}?case=K31&delay=300")
        log = []
        tab_until(page, log, lambda f: f["id"] == "nl-input", "Tab 到輸入框")
        press(page, "Enter", log, "Enter 送出", wait=800)
        k31_form(page, log, "送出預約")
        out.append(("flow_K31：輸入→後端驗證失敗→用表單訂", finish(page, log)))
    else:
        page.goto(f"{uri}?state=empty&delay=300")
        log = []
        tab_until(page, log, lambda f: f["name"].startswith("倫敦時間下週二"), "Tab 到 P04 例句")
        press(page, "Enter", log, "Enter 帶入例句（焦點回輸入框）")
        press(page, "Enter", log, "Enter 送出", wait=800)
        tab_until(page, log, lambda f: f["name"] == "確認預約", "Tab 到確認預約")
        press(page, "Enter", log, "Enter 確認", wait=200)
        out.append(("flow_P04：空狀態→例句→提案→確認", finish(page, log)))

        page.goto(f"{uri}?state=empty&delay=300")
        log = []
        tab_until(page, log, lambda f: f["id"] == "nl-input", "Tab 到輸入框")
        page.keyboard.type("幫我訂 12/24 整天的 Tokyo")
        press(page, "Enter", log, "Enter 送出", wait=800)
        k31_form(page, log, "建立預約")
        out.append(("flow_K31：輸入→錯誤→用表單訂", finish(page, log)))
    return out


def escape_tests(kind: str, page: Page, uri: str) -> list[str]:
    lines = []
    cases = ([("case=P04", "nl-input"), ("case=K31&state=backend_fail", "f1-room")] if kind == "index"
             else [("state=empty", "nl-input"), ("state=error&error=backend_fail", "f1-room")])
    for q, el_id in cases:
        page.goto(f"{uri}?{q}")
        page.focus(f"#{el_id}")
        before = page.evaluate(DOM_JS)
        page.keyboard.press("Escape")
        after = page.evaluate(DOM_JS)
        lines.append(f"  ?{q} 焦點在 #{el_id} 按 Escape：{'畫面與焦點都沒變' if before == after else '有變化 ' + before + ' → ' + after}")
    return lines


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="+")
    ap.add_argument("--json", help="逐步紀錄另存成 JSON")
    a = ap.parse_args()
    record: dict = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        print(f"chromium {browser.version}（headless）；視窗 {VIEWPORT['width']}x{VIEWPORT['height']}")
        for h in a.html:
            path = pathlib.Path(h).resolve()
            kind = "index" if path.name.startswith("index") else "states"
            uri = path.as_uri()
            print(f"\n==== {path.name}（{kind} 系列）sha256 {hashlib.sha256(path.read_bytes()).hexdigest()[:12]}")
            ctx = browser.new_context(viewport=VIEWPORT, locale="zh-TW", reduced_motion="reduce")
            ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file://") else r.abort())
            page = ctx.new_page()
            rec: dict = {"order": {}, "flows": {}, "escape": []}
            summary = {"full": 0, "partial": 0, "no_ring": 0, "steps": 0}
            for name, q in ORDER_SCENARIOS[kind]:
                for key in ("Tab", "Shift+Tab"):
                    page.goto(f"{uri}?{q}")
                    if key == "Shift+Tab":
                        page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
                    seq, verdict = walk(page, key)
                    rec["order"][f"{name}/{key}"] = {"verdict": verdict, "steps": seq}
                    print(f"\n-- {name}：從{'頁首按 Tab' if key == 'Tab' else '頁尾按 Shift+Tab'}（焦點停留 {len([s for s in seq if s])} 次）→ {verdict}")
                    for i, f in enumerate(seq, 1):
                        print(fmt(i, f))
                        if f:
                            summary["steps"] += 1
                            summary[f["cover"]] = summary.get(f["cover"], 0) + 1
                            if not f["focus_visible"]:
                                summary["no_ring"] += 1
            for title, log in flows(kind, page, uri):
                rec["flows"][title] = log
                result = log[-1]["result"]
                log = log[:-1]
                print(f"\n-- {title}（共按 {len(log)} 次鍵，另外打字不計）")
                for i, step in enumerate(log, 1):
                    f = step["focus"]
                    print(f"  {i:2d}  {step['key']:9s} {step['note']} → " + (fmt(0, f)[6:] if f else "（body）"))
                    if f:
                        summary["steps"] += 1
                        summary[f["cover"]] = summary.get(f["cover"], 0) + 1
                print(f"  結果：{result}")
            print("\n-- Escape")
            esc = escape_tests(kind, page, uri)
            rec["escape"] = esc
            print("\n".join(esc))
            print(f"\n-- 小計：焦點落點 {summary['steps']} 次；整個被橫幅蓋住 {summary.get('full', 0)} 次；"
                  f"部分被蓋住 {summary.get('partial', 0)} 次；Tab 走到但沒有 :focus-visible {summary['no_ring']} 次")
            record[path.name] = rec
            ctx.close()
        browser.close()
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(record, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
