"""A11Y-03 的佐證：320px 寬時，哪些元素的右緣超出 320（在 lab/ 執行：uv run python runs/ch37_axe/reflow_culprit.py）。"""
import pathlib
from playwright.sync_api import sync_playwright
CASES = [("index.html", "case=P04&state=proposal"), ("states.html", "state=success&case=P04"),
         ("index-a11y.html", "case=P04&state=proposal"), ("states-a11y.html", "state=success&case=P04")]
JS = """() => [...document.querySelectorAll('body *')].filter(e => e.getBoundingClientRect().right > 320.5)
  .map(e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className ? '.' + e.className : '') + ' 右緣 ' + Math.round(e.getBoundingClientRect().right) + 'px'
       + (e.closest('.switcher') ? '（切換器）' : '（產品或頁面）'))"""
with sync_playwright() as pw:
    b = pw.chromium.launch()
    for f, q in CASES:
        p = b.new_page(viewport={"width": 320, "height": 800}, locale="zh-TW")
        p.goto(pathlib.Path("artifacts/prototype", f).resolve().as_uri() + "?" + q)
        over = p.evaluate(JS)
        print(f"{f}?{q}  scrollWidth {p.evaluate('document.documentElement.scrollWidth')}px；超出 320 的元素 {len(over)} 個")
        for o in over:
            print("   ", o)
        p.close()
    b.close()
