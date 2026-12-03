#!/usr/bin/env python3
"""練習 D：用 Playwright 把排會原型的每個狀態點過一遍、斷言關鍵元素、截圖。

  cd ai/ai_pm/lab
  uv run playwright install chromium                                  # 第一次
  uv run python scripts/sched_prototype_fixtures.py --check           # 假資料和凍結輸出一致
  uv run python artifacts/practice-d/prototype/check_prototype.py     # 檢查 index.html，截圖到 screenshots/
  uv run python artifacts/practice-d/prototype/check_prototype.py \\
      --html runs/practice_d/prototype/workdir_after/index.html --shots /tmp/aipm/practice-d/shots_draft   # Claude 的草稿

做法照 Ch 23 的 artifacts/prototype/check_prototype.py：
- 元素一律用 get_by_role／get_by_label 找（找不到就代表無障礙樹裡沒有它）。
- 內嵌的假資料要和 fixtures.json 完全相同；reply、question 再用 get_by_text(exact=True) 逐字比對（原型不准潤飾模型輸出）。
- 卡片上的每一位與會者的當地時間要等於 fixtures.json 的 backend（卡片由後端資料畫，不取自 reply）；assumptions 不得出現在畫面上。
- 頁面發出任何不是 file:// 的請求、有 JavaScript 錯誤、原始碼出現 new Date( 或 Date.now，都算失敗。
結束碼：全部通過 0，否則 1。輸出每一步 PASS／FAIL 一行。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

from playwright.sync_api import Page, expect, sync_playwright

HERE = pathlib.Path(__file__).resolve().parent

results: list[tuple[str, bool, str]] = []


def check(name: str, fn) -> None:
    try:
        fn()
        results.append((name, True, ""))
        print(f"PASS {name}")
    except Exception as e:  # noqa: BLE001
        msg = str(e).splitlines()[0][:200]
        results.append((name, False, msg))
        print(f"FAIL {name}: {msg}")


def title(card: dict) -> str:
    m, d = card["date"][5:7], card["date"][8:10]
    return f"{m}/{d}（{card['weekday']}）{card['start']}–{card['end']}"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--html", default=str(HERE / "index.html"))
    ap.add_argument("--fixtures", default=str(HERE / "fixtures.json"))
    ap.add_argument("--shots", default=str(HERE / "screenshots"))
    a = ap.parse_args()

    html = pathlib.Path(a.html).resolve()
    shots = pathlib.Path(a.shots).resolve()
    shots.mkdir(parents=True, exist_ok=True)
    fx = json.loads(pathlib.Path(a.fixtures).read_text(encoding="utf-8"))
    case = {c["id"]: c for c in fx["cases"]}
    src = html.read_text(encoding="utf-8")
    base = html.as_uri()
    print(f"html {html.name} sha256 {hashlib.sha256(src.encode()).hexdigest()[:12]}")

    def static_checks() -> None:
        bad = [p for p in (r"new Date\(", r"Date\.now", r"\bfetch\(", r"XMLHttpRequest", r"https?://") if re.search(p, src)]
        assert not bad, f"原始碼含禁用寫法：{bad}"

    check("靜態：沒有 new Date／Date.now／fetch／外部網址", static_checks)

    def embedded_fixtures() -> None:
        m = re.search(r'<script type="application/json" id="fixtures">\s*(.*?)\s*</script>', src, re.S)
        assert m, "找不到內嵌的 fixtures"
        assert json.loads(m.group(1)) == fx, "內嵌的假資料和 fixtures.json 不同（模型輸出或後端資料被改過？）"

    check("靜態：內嵌的假資料和 fixtures.json 完全相同", embedded_fixtures)

    external: list[str] = []
    js_errors: list[str] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        print(f"chromium {browser.version}")
        ctx = browser.new_context(viewport={"width": 900, "height": 1100}, locale="zh-TW")

        def guard(route):
            url = route.request.url
            if url.startswith("file://"):
                route.continue_()
            else:
                external.append(url)
                route.abort()

        ctx.route("**/*", guard)
        page: Page = ctx.new_page()
        page.on("pageerror", lambda e: js_errors.append(str(e)))

        def go(query: str) -> None:
            page.goto(f"{base}?{query}")

        def shot(name: str) -> None:
            page.screenshot(path=str(shots / name), full_page=True)

        def cards_match(cid: str, local: bool = True) -> None:
            for card in case[cid]["backend"]["cards"]:
                art = page.get_by_role("article", name=title(card))
                expect(art).to_be_visible()
                expect(art.get_by_role("button", name="選這個時段")).to_be_visible()
                for lt in card["local_times"]:
                    row = art.get_by_role("listitem").filter(has_text=lt["name"])
                    if local:
                        expect(row).to_contain_text(f"{lt['local_start']}–{lt['local_end']}")
                        expect(row).to_contain_text("工作時間內" if lt["in_work_hours"] else "工作時間外")
                    else:
                        expect(row).to_have_count(0)
                if card["room"]:
                    expect(art).to_contain_text(card["room"]["name"])
                    expect(art).to_contain_text(f"{card['room']['capacity']}")
                else:
                    expect(art).to_contain_text("純線上")
            expect(page.get_by_role("article")).to_have_count(len(case[cid]["backend"]["cards"]))

        def no_assumptions(cid: str) -> None:
            body = page.locator("main").inner_text()
            shown = [s for s in case[cid]["model_output"].get("assumptions") or [] if s in body]
            assert not shown, f"assumptions 出現在畫面上：{shown[:1]}"

        # 1. 空狀態
        def empty() -> None:
            go("case=SA07&state=empty")
            box = page.get_by_role("textbox", name="用一句話排會")
            expect(box).to_have_value("")
            page.get_by_role("button", name="送出").click()
            expect(box).to_have_attribute("aria-invalid", "true")
            expect(page.get_by_role("region", name="可以這樣講")).to_be_visible()
            shot("01_empty.png")

        check("空狀態：輸入框是空的、有例句；空白送出會提示", empty)

        # 2. 主要路徑：輸入 → 載入中 → 候選卡 → 選一個
        def flow_sa07() -> None:
            go("case=SA07&delay=800")
            box = page.get_by_role("textbox", name="用一句話排會")
            expect(box).to_have_value(case["SA07"]["text"])
            page.get_by_role("button", name="送出").click()
            expect(page.get_by_role("status")).to_be_visible()
            shot("02_loading.png")
            expect(page.get_by_role("heading", name="選一個時段")).to_be_visible()
            expect(page.get_by_role("heading", name="選一個時段")).to_be_focused()
            out = case["SA07"]["model_output"]
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            cards_match("SA07")
            no_assumptions("SA07")
            reg = page.get_by_role("region", name="系統理解的條件")
            for name in case["SA07"]["backend"]["attendee_names"].values():
                expect(reg).to_contain_text(name)
            expect(reg.get_by_role("button", name="修改條件")).to_be_visible()
            expect(page.get_by_role("region", name="行事曆資料")).to_contain_text("12/02 13:50")
            shot("03_result_SA07.png")
            second = case["SA07"]["backend"]["cards"][1]
            page.get_by_role("article", name=title(second)).get_by_role("button", name="選這個時段").click()
            st = page.get_by_role("status")
            expect(st.get_by_role("heading", name="邀請已送出")).to_be_focused()
            expect(st).to_contain_text(title(second))
            expect(st).to_contain_text("純線上")
            shot("04_chosen_SA07.png")

        check("SA07 主要路徑：輸入→載入中→三張候選卡（當地時間、純線上、理由）→選第二張→成功", flow_sa07)

        def other_suggest() -> None:
            for cid, fname in (("SA25", "05_result_SA25.png"), ("SA22", "06_result_SA22.png"),
                               ("SA06", "07_result_SA06.png"), ("SA08", "08_result_SA08.png")):
                go(f"case={cid}&state=result")
                expect(page.get_by_text(case[cid]["model_output"]["reply"], exact=True)).to_be_visible()
                cards_match(cid)
                no_assumptions(cid)
                shot(fname)
            expect(page.get_by_role("region", name="系統理解的條件")).to_contain_text("工作時間外的例外")

        check("SA25、SA22、SA06、SA08：卡片和後端資料一致、有房／純線上、工作時間外標得出來、不顯示 assumptions", other_suggest)

        def variants() -> None:
            go("case=SA25&state=result&local=off&why=off&reply=off&fresh=stale")
            cards_match("SA25", local=False)
            expect(page.get_by_role("heading", name="為什麼列這個時段")).to_have_count(0)
            expect(page.get_by_role("region", name="排會助理的說明")).to_have_count(0)
            expect(page.get_by_role("region", name="行事曆資料")).to_contain_text("超過 12 小時沒更新")
            shot("09_result_SA25_local_off_why_off_reply_off_stale.png")
            go("case=SA25&state=result&fresh=off")
            expect(page.get_by_role("region", name="行事曆資料")).to_have_count(0)

        check("變體 local／why／reply=off、fresh=stale／off", variants)

        # 3. 追問
        def clarify() -> None:
            go("case=SA14&delay=300")
            page.get_by_role("button", name="送出").click()
            expect(page.get_by_role("heading", name="還要確認一件事")).to_be_visible()
            out = case["SA14"]["model_output"]
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            expect(page.get_by_text(out["question"], exact=True)).to_be_visible()
            page.get_by_role("textbox", name="你的回答").fill("佐藤健")
            page.get_by_role("button", name="回答").click()
            expect(page.get_by_text(re.compile("原型到此為止"))).to_be_visible()
            expect(page.get_by_role("article")).to_have_count(0)
            expect(page.get_by_role("button", name="改用表單")).to_be_visible()
            shot("10_clarify_SA14.png")

        check("SA14 追問：reply 與 question 原文；回答後不編第二輪", clarify)

        # 4. 婉拒（放寬建議 → 下一步）
        def decline() -> None:
            go("case=SA16&state=decline")
            out = case["SA16"]["model_output"]
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            expect(page.get_by_role("region", name="系統理解的條件")).to_be_visible()
            box = page.get_by_role("textbox", name="照建議改寫這句話")
            expect(box).to_have_value(case["SA16"]["text"])
            box.fill(case["SA16"]["text"] + "，Oliver 早上七點半可以")
            page.get_by_role("button", name="再試一次").click()
            expect(page.get_by_text(re.compile("改寫後的句子沒有凍結的模型輸出"))).to_be_visible()
            expect(page.get_by_role("article")).to_have_count(0)
            shot("11_decline_SA16.png")
            page.get_by_role("button", name="改用表單").click()
            expect(page.get_by_role("heading", name="用表單找時段")).to_be_focused()
            q = out["query"]
            expect(page.get_by_label("時長（分鐘）")).to_have_value(str(q["duration_min"]))
            expect(page.get_by_label("從")).to_have_value(q["date_from"])
            expect(page.get_by_label("到")).to_have_value(q["date_to"])
            page.get_by_role("button", name="找時段").click()
            shot("12_form_from_decline_SA16.png")

        check("SA16 婉拒：reply 原文、條件、改寫再試（不編結果）、改用表單帶入條件", decline)

        def decline_sa18() -> None:
            go("case=SA18&state=decline")
            expect(page.get_by_text(case["SA18"]["model_output"]["reply"], exact=True)).to_be_visible()
            shot("13_decline_SA18.png")

        check("SA18 婉拒（台北＋紐約沒有共同上班時間）：reply 原文", decline_sa18)

        # 5. 錯誤
        def error() -> None:
            go("case=SA07&state=error")
            expect(page.get_by_role("alert")).to_contain_text("這句話目前無法處理")
            expect(page.get_by_role("article")).to_have_count(0)
            shot("14_error.png")
            page.get_by_role("button", name="改用表單").click()
            expect(page.get_by_role("heading", name="用表單找時段")).to_be_visible()
            expect(page.get_by_label("與會者")).to_have_value("")
            expect(page.get_by_label("時長（分鐘）")).to_have_value("")

        check("錯誤：alert、不顯示候選、改用表單是空白的", error)

        def loading_hold() -> None:
            go("case=SA07&state=loading")
            page.wait_for_timeout(1500)
            expect(page.get_by_role("status")).to_be_visible()
            expect(page.get_by_role("article")).to_have_count(0)

        check("state=loading 停住不往下走", loading_hold)

        def switcher() -> None:
            go("case=SA07&state=result")
            page.get_by_role("combobox", name="案例").select_option("SA22")
            expect(page).to_have_url(re.compile(r"case=SA22"))
            expect(page.get_by_text(case["SA22"]["model_output"]["reply"], exact=True)).to_be_visible()
            opts = page.get_by_role("combobox", name="案例").inner_text()
            assert "role_in_prototype" not in opts and "主要路徑" not in opts, "case 選單洩漏了 role_in_prototype"

        check("切換器：選案例會更新 URL 並重畫；不列 role_in_prototype", switcher)

        def keyboard() -> None:
            go("case=SA07&delay=0")
            page.get_by_role("textbox", name="用一句話排會").focus()
            page.keyboard.press("Enter")
            expect(page.get_by_role("heading", name="選一個時段")).to_be_focused()
            for _ in range(40):
                page.keyboard.press("Tab")
                if page.evaluate("document.activeElement.textContent") == "選這個時段":
                    break
            page.keyboard.press("Enter")
            expect(page.get_by_role("heading", name="邀請已送出")).to_be_focused()

        check("鍵盤：Enter 送出、Tab 走到第一張卡的「選這個時段」、Enter 選定", keyboard)

        def reflow() -> None:
            page.set_viewport_size({"width": 320, "height": 800})
            for q in ("case=SA25&state=result", "case=SA16&state=decline", "case=SA08&state=form", "case=SA07&state=empty"):
                go(q)
                w = page.evaluate("document.documentElement.scrollWidth")
                assert w <= 320, f"{q} 在 320px 寬有左右捲動（scrollWidth {w}）"
            go("case=SA25&state=result")
            shot("15_result_SA25_320px.png")
            page.set_viewport_size({"width": 900, "height": 1100})

        check("320px 寬沒有左右捲動（WCAG 1.4.10）", reflow)

        check("沒有對外請求", lambda: (_ for _ in ()).throw(AssertionError(external)) if external else None)
        check("沒有 JavaScript 錯誤", lambda: (_ for _ in ()).throw(AssertionError(js_errors)) if js_errors else None)
        browser.close()

    n_fail = sum(1 for _, ok, _ in results if not ok)
    print(f"{len(results)} checks, {len(results) - n_fail} passed, {n_fail} failed")
    print("screenshots:", ", ".join(sorted(p.name for p in shots.glob("*.png"))))
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
