#!/usr/bin/env python3
"""Ch 36：檢查四種介面狀態的原型（states.html）並截四張圖；順便量兩條介面規則的數字。

  cd ai/ai_pm/lab
  uv run python artifacts/prototype/check_states.py                  # 截圖到 artifacts/prototype/screenshots/states-*.png
  uv run python artifacts/prototype/check_states.py --shots /tmp/x   # 截圖放別處（不覆寫 LAB 裡的截圖）

- 和 check_prototype.py 同一套做法：元素用 get_by_role／get_by_label 找；內嵌假資料要和 fixtures.json 完全相同；
  不准有對外請求、JavaScript 錯誤、new Date／Date.now。
- 四種狀態：empty（空狀態）、loading（載入中）、error（錯誤，含 AI 的提案沒通過後端檢查）、success（成功：AI 給出提案）。
- 規則量測（ui-rules.md 引用）：
  (a) 每個畫面「看得到、沒停用的主要按鈕」有幾個（實心藍底；原型切換器不算），index.html 與 states.html 都量；
  (b) 兩個檔案的 margin／padding／gap 用了幾種不同的長度值。
結束碼：全部通過 0，否則 1。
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


SPACING_PROPS = re.compile(r"\b(?:margin|padding|gap|row-gap|column-gap)(?:-(?:top|right|bottom|left))?\s*:\s*([^;'\"}]+)")


def spacing_values(src: str) -> list[str]:
    """CSS 與行內 style 字串裡 margin／padding／gap 用到的長度值（var() 先換成 :root 的值；0 與 auto 不算）。"""
    root = dict(re.findall(r"(--[\w-]+)\s*:\s*([^;]+);", src))
    vals: set[str] = set()
    for m in SPACING_PROPS.finditer(src):
        for tok in m.group(1).replace("!important", "").split():
            vm = re.fullmatch(r"var\((--[\w-]+)\)", tok)
            if vm:
                tok = root.get(vm.group(1), tok).strip()
            if tok in ("0", "auto"):
                continue
            vals.add(tok)

    def key(v: str) -> float:
        n = re.match(r"[\d.]+", v)
        return float(n.group(0)) if n else 1e9

    return sorted(vals, key=key)


PRIMARY_JS = """
() => {
  const blue = ['rgb(31, 79, 191)', 'rgb(22, 58, 143)'];
  const out = [];
  for (const b of document.querySelectorAll('main button')) {
    const r = b.getBoundingClientRect();
    const cs = getComputedStyle(b);
    if (b.disabled || r.width === 0 || r.height === 0 || cs.visibility === 'hidden') continue;
    if (blue.includes(cs.backgroundColor)) out.push(b.textContent.trim());
  }
  return out;
}
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--html", default=str(HERE / "states.html"))
    ap.add_argument("--index", default=str(HERE / "index.html"), help="對照量測用的 Ch 23 原型")
    ap.add_argument("--fixtures", default=str(HERE / "fixtures.json"))
    ap.add_argument("--shots", default=str(HERE / "screenshots"))
    a = ap.parse_args()

    html = pathlib.Path(a.html).resolve()
    index = pathlib.Path(a.index).resolve()
    shots = pathlib.Path(a.shots).resolve()
    shots.mkdir(parents=True, exist_ok=True)
    fx = json.loads(pathlib.Path(a.fixtures).read_text(encoding="utf-8"))
    case = {c["id"]: c for c in fx["cases"]}
    src = html.read_text(encoding="utf-8")
    isrc = index.read_text(encoding="utf-8")
    base = html.as_uri()
    print(f"html {html.name} sha256 {hashlib.sha256(src.encode()).hexdigest()[:12]}")
    print(f"index {index.name} sha256 {hashlib.sha256(isrc.encode()).hexdigest()[:12]}")

    def static_checks() -> None:
        bad = [p for p in (r"new Date\(", r"Date\.now", r"\bfetch\(", r"XMLHttpRequest", r"https?://") if re.search(p, src)]
        assert not bad, f"原始碼含禁用寫法：{bad}"

    check("靜態：沒有 new Date／Date.now／fetch／外部網址", static_checks)

    def embedded_fixtures() -> None:
        m = re.search(r'<script type="application/json" id="fixtures">\s*(.*?)\s*</script>', src, re.S)
        assert m, "找不到內嵌的 fixtures"
        assert json.loads(m.group(1)) == fx, "內嵌的假資料和 fixtures.json 不同（模型輸出被改過？）"

    check("靜態：內嵌的假資料和 fixtures.json 完全相同", embedded_fixtures)

    external: list[str] = []
    js_errors: list[str] = []
    primary_counts: list[tuple[str, str, list[str]]] = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        print(f"chromium {browser.version}")
        # reduced_motion：載入中的進度條不動，截圖才每次一樣
        ctx = browser.new_context(viewport={"width": 900, "height": 1100}, locale="zh-TW", reduced_motion="reduce")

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

        def go(query: str, uri: str = base) -> None:
            page.goto(f"{uri}?{query}")

        def shot(name: str) -> None:
            page.screenshot(path=str(shots / name), full_page=True)

        def primaries(label: str, file: str) -> list[str]:
            got = page.evaluate(PRIMARY_JS)
            primary_counts.append((file, label, got))
            return got

        # 1. 空狀態
        def empty() -> None:
            go("state=empty")
            box = page.get_by_role("textbox", name="用一句話訂會議室")
            expect(box).to_have_value("")
            expect(page.get_by_role("heading", name="可以這樣說（點一下帶進輸入框）")).to_be_visible()
            for cid in ("P01", "P04", "P05"):
                expect(page.get_by_role("button", name=case[cid]["text"], exact=True)).to_be_visible()
            expect(page.get_by_role("heading", name="一句話做不到的事")).to_be_visible()
            expect(page.get_by_role("button", name="改用表單")).to_be_visible()
            assert primaries("empty", "states.html") == ["找會議室"]
            shot("states-empty.png")
            # 空字串不送出（HO-E24）
            page.get_by_role("button", name="找會議室").click()
            expect(page.get_by_role("alert")).to_have_text("請先輸入一句話，或點下面的例句。")
            expect(box).to_be_focused()

        check("empty：輸入框空白、三句例句、做不到的事、改用表單；只有一個主要按鈕；空字串不送出", empty)

        def empty_to_success() -> None:
            go("state=empty&delay=300")
            page.get_by_role("button", name=case["P04"]["text"], exact=True).click()
            box = page.get_by_role("textbox", name="用一句話訂會議室")
            expect(box).to_have_value(case["P04"]["text"])
            expect(box).to_be_focused()
            page.get_by_role("button", name="找會議室").click()
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible()
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_focused()

        check("empty → 點例句 → 送出 → success（焦點移到提案標題）", empty_to_success)

        # 2. 載入中
        def loading() -> None:
            go("state=loading&case=P04&slow=on")
            st = page.get_by_role("status")
            expect(st).to_contain_text("正在找會議室與時段")
            expect(st).to_contain_text("還沒有建立任何預約。")
            expect(st).to_contain_text(case["P04"]["text"])
            expect(st).to_contain_text("比平常久")
            expect(page.get_by_role("button", name="找會議室")).to_be_disabled()
            expect(page.get_by_role("button", name="改用表單")).to_be_visible()
            assert primaries("loading（slow=on）", "states.html") == []
            shot("states-loading.png")
            page.wait_for_timeout(1500)
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_have_count(0)

        check("loading：status 說明正在做什麼、還沒建立預約、比平常久時可改用表單；停住不往下走", loading)

        def loading_slow_timer() -> None:
            go("state=empty&delay=6800")
            page.get_by_role("button", name=case["P05"]["text"], exact=True).click()
            page.get_by_role("button", name="找會議室").click()
            st = page.get_by_role("status")
            expect(st).not_to_contain_text("比平常久")
            expect(page.get_by_role("button", name="改用表單")).to_be_hidden()
            page.wait_for_timeout(6300)
            expect(st).to_contain_text("比平常久")
            expect(page.get_by_role("button", name="改用表單")).to_be_visible()
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible(timeout=3000)

        check("loading：等超過 6 秒才出現「比平常久」，之後照常出提案", loading_slow_timer)

        # 3. 錯誤：AI 的提案沒通過後端檢查（K31，P1）
        def error_backend() -> None:
            go("state=error&error=backend_fail")
            alert = page.get_by_role("alert").filter(has_text="找不到符合條件的時段")
            expect(alert).to_be_visible()
            expect(alert).to_contain_text("沒有建立任何預約。")
            expect(alert).to_contain_text("日期已經幫你帶好")
            expect(alert).not_to_contain_text("4 小時")
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_have_count(0)
            out = case["K31"]["model_output"]
            expect(page.get_by_role("textbox", name="用一句話訂會議室")).to_have_value(case["K31"]["text"])
            expect(page.get_by_role("combobox", name="房間")).to_have_value("")
            expect(page.get_by_label("日期")).to_have_value(out["date"])
            expect(page.get_by_label("開始（台北時間）")).to_have_value("")
            expect(page.get_by_label("結束（台北時間）")).to_have_value("")
            assert primaries("error backend_fail", "states.html") == ["建立預約"]
            shot("states-error.png")

        check("error backend_fail：不顯示提案、不說哪條沒過、說沒建立預約；HO-E14 只帶日期不帶時間與房間", error_backend)

        def error_backend_flow() -> None:
            go("state=empty&delay=300")
            page.get_by_role("textbox", name="用一句話訂會議室").fill(case["K31"]["text"])
            page.get_by_role("button", name="找會議室").click()
            expect(page.get_by_role("heading", name="找不到符合條件的時段")).to_be_focused()

        check("error backend_fail（走流程，K31 原句）：焦點移到錯誤標題", error_backend_flow)

        def error_timeout() -> None:
            for kind, head in (("timeout", "這句話沒有及時處理完"), ("api_error", "這句話目前無法處理")):
                go(f"state=error&error={kind}")
                alert = page.get_by_role("alert")
                expect(alert).to_contain_text(head)
                expect(alert).to_contain_text("沒有建立任何預約。")
                assert primaries(f"error {kind}", "states.html") == ["改用表單"]
                page.get_by_role("button", name="改用表單").click()
                expect(page.get_by_role("heading", name="用表單預約")).to_be_focused()
                expect(page.get_by_label("日期")).to_have_value("")

        check("error timeout／api_error：說沒建立預約；主要按鈕是改用表單；表單空白（HO-E11、HO-E12）", error_timeout)

        # 4. 成功：P04，說明為什麼是這間
        def success() -> None:
            go("state=success&case=P04")
            out = case["P04"]["model_output"]
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible()
            expect(page.get_by_role("heading", name="為什麼推薦這間")).to_be_visible()
            expect(page.get_by_text(out["reply"], exact=True)).to_be_visible()
            for s in out["assumptions"]:
                expect(page.get_by_role("listitem").filter(has_text=s)).to_have_text(s)
            checks = page.locator("ul.checks > li")
            expect(checks).to_have_count(7)
            expect(checks.last).to_have_text("人數不超過容量（以 1 人計）")
            expect(page.locator("ul.unchecked > li")).to_have_count(2)
            expect(page.get_by_text("暫定：你沒有提人數，AI 先填了 1 人")).to_be_visible()
            expect(page.get_by_text("倫敦時間（UTC+0）")).to_be_visible()
            expect(page.get_by_text("台北時間（UTC+8）")).to_be_visible()
            assert primaries("success P04", "states.html") == ["確認預約"]
            shot("states-success.png")
            page.get_by_role("button", name="修改").click()
            expect(page.get_by_role("heading", name="修改預約")).to_be_focused()
            assert primaries("success → 修改", "states.html") == ["確認預約"]
            page.get_by_role("button", name="回到提案卡").click()
            page.get_by_role("button", name="確認預約").click()
            st = page.get_by_role("status")
            expect(st).to_contain_text("Tokyo")
            expect(st).to_contain_text("倫敦 10:00–11:30")

        check("success P04：系統核對過 7 項／沒核對 2 項／AI 原文與假設；只有一個主要按鈕；確認後帶對方時間", success)

        def success_p03() -> None:
            go("state=success&case=P03")
            expect(page.get_by_text(case["P03"]["model_output"]["reply"], exact=True)).to_be_visible()
            expect(page.locator("ul.checks > li")).to_have_count(6)
            expect(page.locator("ul.unchecked > li").first).to_contain_text("設備")
            expect(page.locator("main").get_by_text("暫定")).to_have_count(0)
            page.get_by_role("button", name="確認預約").click()
            expect(page.get_by_role("alert")).to_have_text("請先填人數才能確認預約。")
            expect(page.get_by_role("spinbutton", name="人數")).to_be_focused()

        check("success P03：模型沒填人數 → 不列容量那項、人數必填；「系統核對過」不含設備", success_p03)

        def success_only_passed() -> None:
            # 追問、婉拒、沒過後端的 case 不能被畫成提案卡（REQ-03；ui-rules U6）
            p04 = case["P04"]["model_output"]["reply"]
            for cid in ("P08", "P09", "K31"):
                go(f"state=success&case={cid}")
                expect(page.get_by_text(case[cid]["model_output"]["reply"], exact=True)).to_have_count(0)
                expect(page.get_by_text(p04, exact=True)).to_be_visible()
            go("state=empty&delay=300")
            page.get_by_role("textbox", name="用一句話訂會議室").fill(case["P08"]["text"])
            page.get_by_role("button", name="找會議室").click()
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible()
            expect(page.get_by_text(case["P08"]["model_output"]["reply"], exact=True)).to_have_count(0)

        check("success 只畫通過後端檢查的提案：case=P08／P09／K31 與打 P08 原句都不會出現它們的提案卡", success_only_passed)

        def switcher() -> None:
            go("state=empty")
            page.get_by_role("combobox", name="狀態", exact=True).select_option("success")
            expect(page).to_have_url(re.compile(r"state=success"))
            expect(page.get_by_role("heading", name="預約提案：請確認")).to_be_visible()

        check("切換器：選狀態會更新 URL 並重畫", switcher)

        # 規則量測：index.html（Ch 23 原型）各畫面的主要按鈕
        iuri = index.as_uri()
        for q, label in (
            ("case=P04", "input"),
            ("case=P04&state=loading", "loading"),
            ("case=P04&state=proposal", "proposal P04"),
            ("case=P04&state=edit", "edit P04"),
            ("case=P08&state=clarify", "clarify P08"),
            ("case=P09&state=decline", "decline P09"),
            ("case=P04&state=timeout", "timeout"),
            ("case=K31&state=backend_fail", "backend_fail K31"),
        ):
            go(q, iuri)
            primaries(label, "index.html")

        check("沒有對外請求", lambda: (_ for _ in ()).throw(AssertionError(external)) if external else None)
        check("沒有 JavaScript 錯誤", lambda: (_ for _ in ()).throw(AssertionError(js_errors)) if js_errors else None)
        browser.close()

    print()
    print("規則量測 (a)：每個畫面看得到、沒停用的主要按鈕（main 裡實心藍底的 button）")
    for file, label, got in primary_counts:
        print(f"  {file:12s} {label:24s} {len(got)}  {'、'.join(got) if got else '—'}")
    print("規則量測 (b)：margin／padding／gap 用到的不同長度值")
    for name, s in (("index.html", isrc), ("states.html", src)):
        v = spacing_values(s)
        print(f"  {name:12s} {len(v)} 種：{' '.join(v)}")

    n_fail = sum(1 for _, ok, _ in results if not ok)
    print(f"{len(results)} checks, {len(results) - n_fail} passed, {n_fail} failed")
    print("screenshots:", ", ".join(sorted(p.name for p in shots.glob("states-*.png"))))
    return 1 if n_fail else 0


if __name__ == "__main__":
    sys.exit(main())
