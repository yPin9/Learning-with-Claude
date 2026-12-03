"""A11Y-07 的佐證：從房間欄按 Tab 走過日期欄，每一站截日期欄的圖（在 lab/ 執行：uv run python runs/ch37_keyboard/date_picker_focus.py）。
第 4 站是月曆圖示：:focus-visible 不成立，但 Chromium 自己在圖示外畫了框（看 date_stop4.png）。"""
import pathlib
from playwright.sync_api import sync_playwright
OUT = pathlib.Path("runs/ch37_keyboard")
uri = pathlib.Path("artifacts/prototype/states.html").resolve().as_uri()
with sync_playwright() as pw:
    b = pw.chromium.launch()
    p = b.new_page(viewport={"width": 900, "height": 600}, locale="zh-TW")
    p.goto(uri + "?state=error&error=backend_fail")
    p.focus("#f1-room")
    for i in range(1, 6):
        p.keyboard.press("Tab")
        info = p.evaluate("() => { const e = document.activeElement; return [e.id, e.matches(':focus-visible')]; }")
        print(f"Tab {i}：#{info[0]}  :focus-visible={'是' if info[1] else '否'}")
        if info[0] == "f1-date" and i == 4:
            p.locator("#f1-date").screenshot(path=str(OUT / "date_stop4.png"))
    b.close()
