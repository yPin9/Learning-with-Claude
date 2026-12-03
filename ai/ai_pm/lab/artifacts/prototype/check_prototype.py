#!/usr/bin/env python3
"""Ch 23：用 Playwright 把原型的每個狀態點過一遍、斷言關鍵元素存在、截圖。

  cd ai/ai_pm/lab
  uv run playwright install chromium                     # 第一次
  uv run python artifacts/prototype/check_prototype.py   # 檢查 artifacts/prototype/index.html，截圖到 screenshots/
  uv run python artifacts/prototype/check_prototype.py --html runs/ch23_prototype/workdir_after/index.html --shots /tmp/shots

- 元素一律用 get_by_role／get_by_label 找（找不到就代表無障礙樹裡沒有它，對讀螢幕軟體的人一樣找不到）。
- 內嵌在 index.html 的假資料要和 fixtures.json 完全相同（全部 case）；畫面上走到的 reply、question、assumptions
  再用 get_by_text(exact=True) 逐字比對（原型不准潤飾模型輸出）。
- 頁面發出任何不是 file:// 的請求、或有 JavaScript 錯誤，就算失敗。
- 檔案裡出現 new Date( 或 Date.now 也算失敗：原型的「現在」固定是 2026-12-02 14:05。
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

LAB = pathlib.Path(__file__).resolve().parents[2]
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
        assert json.loads(m.group(1)) == fx, "內嵌的假資料和 fixtures.json 不同（模型輸出被改過？）"

    check("靜態：內嵌的假資料和 fixtures.json 完全相同（全部 case 的模型輸出都沒被改）", embedded_fixtures)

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

        # 1. 主要路徑：輸入 → 載入中 → 提案卡 → 確認
        def flow_p04() -> None:
            go("case=P04&delay=800")
            box = page.get_by_role("textbox", name="用一句話訂會議室")
            expect(box).to_have_value(case["P04"]["text"])
            page.get_by_role("button", name="送出").click()
            expect(page.get_by_role("status")).to_be_visible()
            shot("01_loading.png")
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible()
            out = case["P04"]["model_output"]
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            for s in out["assumptions"]:
                expect(page.get_by_role("listitem").filter(has_text=s)).to_have_text(s)
            expect(page.get_by_text("倫敦時間（UTC+0）")).to_be_visible()
            expect(page.get_by_text("視訊設備、白板")).to_be_visible()
            expect(page.get_by_role("button", name="修改")).to_be_visible()
            shot("02_proposal_P04.png")
            page.get_by_role("button", name="確認預約").click()
            expect(page.get_by_role("heading", name="預約已建立")).to_be_visible()
            expect(page.get_by_role("status")).to_contain_text("Tokyo")
            shot("03_confirmed.png")

        check("P04 主要路徑：輸入→載入中→提案卡→確認", flow_p04)

        # 2. 修改：表單在提案卡的位置展開、欄位帶好
        def edit_p04() -> None:
            go("case=P04&state=proposal")
            page.get_by_role("button", name="修改").click()
            expect(page.get_by_role("heading", name="修改預約")).to_be_visible()
            out = case["P04"]["model_output"]
            expect(page.get_by_role("combobox", name="房間")).to_have_value(out["room"])
            expect(page.get_by_label("日期")).to_have_value(out["date"])
            expect(page.get_by_label("開始（台北時間）")).to_have_value(out["start"])
            expect(page.get_by_label("結束（台北時間）")).to_have_value(out["end"])
            expect(page.get_by_role("button", name="送出預約")).to_be_visible()
            shot("04_edit_P04.png")

        check("P04 修改：表單帶好房間、日期、時間", edit_p04)

        # 3. 變體：關掉設備清單與雙時區
        def plain_p04() -> None:
            go("case=P04&state=proposal&equip=off&tz=off")
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible()
            expect(page.get_by_text("倫敦時間（UTC+0）")).to_have_count(0)
            expect(page.locator("dl.facts").get_by_text("視訊設備、白板")).to_have_count(0)
            shot("05_proposal_P04_equip_off_tz_off.png")

        check("P04 變體 equip=off、tz=off：不顯示設備與對方時間", plain_p04)

        # 4. 設備錯了的提案（P03）：卡片照常顯示，人數空白必填
        def p03() -> None:
            go("case=P03&state=proposal")
            out = case["P03"]["model_output"]
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible()
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            expect(page.locator("dl.facts").get_by_text("螢幕", exact=True)).to_be_visible()
            expect(page.get_by_text("紐約時間（UTC-5）")).to_be_visible()
            shot("06_proposal_P03.png")
            page.get_by_role("button", name="確認預約").click()
            expect(page.get_by_role("alert")).to_have_text("請先填人數才能確認預約。")
            expect(page.get_by_role("spinbutton", name="人數")).to_be_focused()

        check("P03 設備錯的提案：照常顯示；沒填人數不能確認", p03)

        def p03_notes_off() -> None:
            go("case=P03&state=proposal&notes=off")
            expect(page.get_by_text(case["P03"]["model_output"]["reply"], exact=True)).to_have_count(0)
            expect(page.get_by_role("heading", name="系統替你做的假設")).to_have_count(0)
            expect(page.locator("dl.facts").get_by_text("螢幕", exact=True)).to_be_visible()
            shot("07_proposal_P03_notes_off.png")

        check("P03 變體 notes=off：只剩欄位與房間設定", p03_notes_off)

        def p05() -> None:
            go("case=P05&state=proposal")
            expect(page.get_by_text(case["P05"]["model_output"]["reply"], exact=True)).to_be_visible()
            expect(page.get_by_text("東京時間（UTC+9）")).to_be_visible()
            shot("08_proposal_P05.png")

        check("P05 東京時間＋Taipei 房：雙時區顯示", p05)

        # 5. 追問（走流程）
        def clarify() -> None:
            go("case=P08&delay=300")
            page.get_by_role("button", name="送出").click()
            expect(page.get_by_role("heading", name="需要再確認一件事")).to_be_visible()
            out = case["P08"]["model_output"]
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            expect(page.get_by_text(out["question"], exact=True)).to_be_visible()
            page.get_by_role("textbox", name="你的回答").fill("12-11（五）")
            page.get_by_role("button", name="回答").click()
            expect(page.get_by_text("第二輪沒有凍結輸出")).to_be_visible()
            expect(page.get_by_role("button", name="改用表單")).to_be_visible()
            shot("09_clarify_P08.png")

        check("P08 追問：reply 與 question 原文、回答框、改用表單", clarify)

        # 6. 婉拒
        def decline() -> None:
            go("case=P09&state=decline")
            out = case["P09"]["model_output"]
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            expect(page.get_by_text(out["question"], exact=True)).to_have_count(0)
            page.get_by_role("button", name="改用表單").click()
            expect(page.get_by_role("heading", name="用表單預約")).to_be_visible()
            expect(page.get_by_role("combobox", name="房間")).to_have_value("")
            shot("10_decline_P09.png")

        check("P09 婉拒：reply 原文、不顯示要名字的 question、改用表單", decline)

        # 7. 錯誤：模型逾時
        def timeout() -> None:
            go("case=P04&state=timeout")
            expect(page.get_by_role("alert")).to_contain_text("這句話沒有及時處理完")
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_have_count(0)
            expect(page.get_by_role("button", name="改用表單")).to_be_visible()
            shot("11_timeout.png")

        check("逾時：alert、不顯示提案、可改用表單", timeout)

        # 8. 錯誤：後端驗證失敗（走流程，K31 的 12 小時沒過 P1）
        def backend_fail() -> None:
            go("case=K31&delay=300")
            page.get_by_role("button", name="送出").click()
            alert = page.get_by_role("alert").filter(has_text="找不到符合條件的時段")
            expect(alert).to_be_visible()
            expect(alert).not_to_contain_text("4 小時")
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_have_count(0)
            out = case["K31"]["model_output"]
            expect(page.get_by_role("combobox", name="房間")).to_have_value("")
            expect(page.get_by_label("日期")).to_have_value(out["date"])
            expect(page.get_by_label("開始（台北時間）")).to_have_value(out["start"])
            expect(page.get_by_label("結束（台北時間）")).to_have_value(out["end"])
            shot("12_backend_fail_K31.png")

        check("K31 後端驗證失敗：不顯示提案、不說哪條沒過、表單帶日期時間不帶房間", backend_fail)

        # 9. 載入中可以停住
        def loading_hold() -> None:
            go("case=P04&state=loading")
            page.wait_for_timeout(1500)
            expect(page.get_by_role("status")).to_be_visible()
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_have_count(0)

        check("state=loading 停住不往下走", loading_hold)

        # 10. 切換器：用 select 切 case 會改 URL
        def switcher() -> None:
            go("case=P04&state=proposal")
            page.get_by_role("combobox", name="case").select_option("P05")
            expect(page).to_have_url(re.compile(r"case=P05"))
            expect(page.get_by_text("東京時間（UTC+9）")).to_be_visible()

        check("切換器：選 case 會更新 URL 並重畫", switcher)

        check("沒有對外請求", lambda: (_ for _ in ()).throw(AssertionError(external)) if external else None)
        check("沒有 JavaScript 錯誤", lambda: (_ for _ in ()).throw(AssertionError(js_errors)) if js_errors else None)
        browser.close()

    n_fail = sum(1 for _, ok, _ in results if not ok)
    print(f"{len(results)} checks, {len(results) - n_fail} passed, {n_fail} failed")
    print("screenshots:", ", ".join(sorted(p.name for p in shots.glob("*.png"))))
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
