#!/usr/bin/env python3
"""Ch 37：用 Playwright 打開原型的每個畫面，注入 axe-core 掃描，凍結結果。

  cd ai/ai_pm/lab
  npm ci                                   # 第一次：裝 package.json 釘的 axe-core 4.14.1 到 node_modules/
  uv run python scripts/axe_scan.py artifacts/prototype/index.html artifacts/prototype/states.html --out /tmp/aipm/ch37/axe

- 畫面清單寫在 SCENARIOS：index 系列（Ch 23 原型與它的修正版）與 states 系列（Ch 36 四狀態版與它的修正版）。
  只開預設網址只會掃到輸入畫面；表單、錯誤訊息這些要點過才會出現，所以有些畫面會先點按鈕再掃。
- axe 用預設規則集（WCAG 2.0／2.1／2.2 的 A、AA 規則加 best-practice；AAA 與實驗性規則預設關閉），
  另外打開 target-size（WCAG 2.2 SC 2.5.8；axe 4.14.1 預設是關的，不打開就沒有跑）。
- 每個畫面寫一個 JSON：violations 與 incomplete 全文保留；passes 與 inapplicable 只留規則 id 與節點數（全文太大）。
- 另外用 320 CSS px 寬的視窗打開同一批畫面，量頁面要不要左右捲（SC 1.4.10 Reflow）。
- 終端輸出：每個畫面的違規與「要人看」（incomplete）計數，最後彙總規則與實際跑了哪些 WCAG 2.2 新規則。
axe 只能抓到一部分問題（axe-core README：平均約 57%）；0 違規不代表沒有無障礙問題。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys
from collections import Counter, defaultdict

from playwright.sync_api import Page, sync_playwright

LAB = pathlib.Path(__file__).resolve().parents[1]
AXE = LAB / "node_modules" / "axe-core" / "axe.min.js"
AXE_VERSION = "4.14.1"
RUN_OPTIONS = {"rules": {"target-size": {"enabled": True}}}

# (名稱, URL 參數, 掃描前要點的按鈕名稱或 None)
SCENARIOS = {
    "index": [
        ("input", "case=P04", None),
        ("loading", "case=P04&state=loading", None),
        ("proposal_P04", "case=P04&state=proposal", None),
        ("proposal_P03", "case=P03&state=proposal", None),
        ("proposal_P03_confirm_error", "case=P03&state=proposal", "確認預約"),
        ("confirmed", "case=P04&state=confirmed", None),
        ("edit_P04", "case=P04&state=edit", None),
        ("clarify_P08", "case=P08&state=clarify", None),
        ("decline_P09_form", "case=P09&state=decline", "改用表單"),
        ("timeout_form", "case=P04&state=timeout", "改用表單"),
        ("backend_fail_K31", "case=K31&state=backend_fail", None),
        ("backend_fail_K31_submit_error", "case=K31&state=backend_fail", "送出預約"),
    ],
    "states": [
        ("empty", "state=empty", None),
        ("empty_submit_error", "state=empty", "找會議室"),
        ("empty_form", "state=empty", "改用表單"),
        ("loading_slow", "state=loading&case=P04&slow=on", None),
        ("error_backend_fail", "state=error&error=backend_fail", None),
        ("error_backend_fail_submit_error", "state=error&error=backend_fail", "建立預約"),
        ("error_timeout_form", "state=error&error=timeout", "改用表單"),
        ("error_api_error", "state=error&error=api_error", None),
        ("success_P04", "state=success&case=P04", None),
        ("success_P03", "state=success&case=P03", None),
        ("success_P03_confirm_error", "state=success&case=P03", "確認預約"),
        ("success_P04_edit", "state=success&case=P04", "修改"),
        ("success_P04_confirmed", "state=success&case=P04", "確認預約"),
    ],
}


def kind_of(path: pathlib.Path) -> str:
    for k in SCENARIOS:
        if path.name.startswith(k):
            return k
    raise SystemExit(f"不知道 {path.name} 屬於哪個系列（檔名要以 index 或 states 開頭）")


def slim(result: dict) -> dict:
    keep = {k: result[k] for k in ("testEngine", "testRunner", "testEnvironment", "toolOptions", "url") if k in result}
    if "url" in keep:  # 不把執行者的家目錄路徑寫進凍結檔（2026-12-03）
        keep["url"] = keep["url"].replace(LAB.as_uri() + "/", "lab:")
    keep["violations"] = result["violations"]
    keep["incomplete"] = result["incomplete"]
    keep["passes"] = [{"id": r["id"], "tags": r["tags"], "nodes": len(r["nodes"])} for r in result["passes"]]
    keep["inapplicable"] = [{"id": r["id"], "tags": r["tags"]} for r in result["inapplicable"]]
    return keep


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("html", nargs="+")
    ap.add_argument("--out", required=True, help="每個畫面一個 JSON 寫到這裡")
    a = ap.parse_args()

    if not AXE.exists():
        raise SystemExit("找不到 node_modules/axe-core/axe.min.js：先在 lab/ 跑 npm ci")
    axe_src = AXE.read_text(encoding="utf-8")
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    print(f"axe.min.js sha256 {hashlib.sha256(axe_src.encode()).hexdigest()[:12]}")
    print(f"axe.run 選項 {json.dumps(RUN_OPTIONS)}")

    totals: dict[str, Counter] = defaultdict(Counter)
    ran_rules: set[str] = set()
    rule_tags: dict[str, list[str]] = {}
    bad = 0
    reflow: dict[str, list[str]] = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        print(f"chromium {browser.version}")
        for h in a.html:
            path = pathlib.Path(h).resolve()
            kind = kind_of(path)
            src = path.read_bytes()
            print(f"\n== {path.name}（{kind} 系列）sha256 {hashlib.sha256(src).hexdigest()[:12]}")
            ctx = browser.new_context(viewport={"width": 900, "height": 1100}, locale="zh-TW")
            ctx.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file://") else r.abort())
            page: Page = ctx.new_page()
            for name, query, click in SCENARIOS[kind]:
                page.goto(f"{path.as_uri()}?{query}")
                if click:
                    page.get_by_role("button", name=click, exact=True).first.click()
                    page.wait_for_timeout(100)
                page.add_script_tag(content=axe_src)
                ver = page.evaluate("axe.version")
                assert ver == AXE_VERSION, f"axe 版本 {ver} 不是 {AXE_VERSION}"
                res = page.evaluate("async (opts) => await axe.run(document, opts)", RUN_OPTIONS)
                slimmed = slim(res)
                (out / f"{path.stem}__{name}.json").write_text(json.dumps(slimmed, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                for group in ("violations", "incomplete", "passes", "inapplicable"):
                    for r in res[group]:
                        ran_rules.add(r["id"])
                        rule_tags[r["id"]] = r["tags"]
                v = [f"{r['id']}({r['impact']},{len(r['nodes'])})" for r in res["violations"]]
                inc = [f"{r['id']}({len(r['nodes'])})" for r in res["incomplete"]]
                for r in res["violations"]:
                    totals[path.name][("violation", r["id"])] += len(r["nodes"])
                for r in res["incomplete"]:
                    totals[path.name][("incomplete", r["id"])] += len(r["nodes"])
                bad += len(res["violations"])
                print(f"{name:34s} violations {len(res['violations'])}: {' '.join(v) or '—'}")
                print(f"{'':34s} incomplete {len(res['incomplete'])}: {' '.join(inc) or '—'}")
            ctx.close()
            # 重排（SC 1.4.10）：視窗 320 CSS px 寬時，頁面要不要左右捲
            narrow = browser.new_context(viewport={"width": 320, "height": 800}, locale="zh-TW")
            narrow.route("**/*", lambda r: r.continue_() if r.request.url.startswith("file://") else r.abort())
            np_ = narrow.new_page()
            wide = []
            for name, query, click in SCENARIOS[kind]:
                np_.goto(f"{path.as_uri()}?{query}")
                if click:
                    np_.get_by_role("button", name=click, exact=True).first.click()
                    np_.wait_for_timeout(100)
                sw = np_.evaluate("document.documentElement.scrollWidth")
                if sw > 320:
                    wide.append(f"{name}({sw}px)")
            reflow[path.name] = wide
            print(f"重排 320px：{len(SCENARIOS[kind])} 個畫面中 {len(wide)} 個要左右捲" + (f"：{' '.join(wide)}" if wide else ""))
            narrow.close()
        browser.close()

    print("\n== 彙總（節點數，同一個元素在不同畫面重複出現會重複算）")
    for f, c in totals.items():
        print(f"{f}:")
        for (kind, rid), n in sorted(c.items()):
            print(f"  {kind:10s} {rid:28s} {n:3d}  tags={','.join(t for t in rule_tags[rid] if t.startswith('wcag') or t == 'best-practice')}")
    wcag22 = sorted(r for r, t in rule_tags.items() if "wcag22aa" in t or "wcag22a" in t)
    print(f"\n實際跑到的規則 {len(ran_rules)} 條；帶 WCAG 2.2 標籤的：{', '.join(wcag22) or '—'}")
    print(f"target-size 有沒有跑：{'有' if 'target-size' in ran_rules else '沒有'}")
    print(f"違規規則合計（各畫面加總）：{bad}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
