"""TestGen-LLM／ACH 式的過濾器：把凍結的模型回覆變成「保證有用」的測試，再多做一步人審輔助。

用法：python filter.py <中性副本（跑過 mutmut）> <修好 B1/B5 的副本> <runs/ch18/變體> <輸出目錄>

對每個 mutant 的回覆：
  0. 回覆是 EQUIVALENT → 記下宣稱，不產生測試
  1. builds   ：抽出 ```python 區塊，pytest 收集得到測試、沒有收集錯誤
  2. passes   ：在原碼上通過（xfail/skip 不算通過）
  3. stable   ：PYTHONHASHSEED=0..4 各跑一次，5 次都通過（TestGen-LLM 也用 5 次）
  4. kills    ：套上目標 mutant 後失敗或逾時（ACH 的 hardening 條件）
以「測試函式」為單位過濾（參數化的函式：每個案例都要過 1–3，任一案例殺掉 mutant 就算 4）。
留下來的函式寫進 <輸出目錄>/test_<mutant>.py。另外對每個函式在「修好版」上跑一次，分成四格：
  原碼過、修好版過 → neutral；原碼過、修好版紅 → LOCK（把現在的行為鎖住）；
  原碼紅、修好版過 → REVEAL（揭露 bug，卻被第 2 步丟掉）；兩邊都紅 → wrong。
"""

import ast
import json
import re
import sys
from pathlib import Path

from mut import keep_only, mutation, run_on

proj, fixed, runs, out = (Path(a).resolve() for a in sys.argv[1:5])
out.mkdir(parents=True, exist_ok=True)
SNIFF = re.compile(r"\binspect\b|getsource|__code__|\bopen\(|read_text|\bast\.")


def fn_of(case: str) -> str:
    return case.split("[")[0]


def by_fn(cases: dict[str, str]) -> dict[str, list[str]]:
    d: dict[str, list[str]] = {}
    for k, v in cases.items():
        d.setdefault(fn_of(k), []).append(v)
    return d


rows = []
for f in sorted(runs.glob("*.json")):
    short = f.stem
    name = "tabsplit." + short
    reply = json.loads(f.read_text()).get("result", "")
    row = {"mutant": short, "claim": "", "fns": 0, "builds": 0, "passes": 0, "stable": 0, "kills": 0,
           "kept": [], "cells": {}, "sniff": []}
    rows.append(row)
    if reply.lstrip().startswith("EQUIVALENT"):
        row["claim"] = "EQUIVALENT"
        continue
    m = re.search(r"```python\n(.*?)```", reply, re.S)
    if not m:
        row["claim"] = "no-code"
        continue
    src = m.group(1)
    orig = run_on(proj, None, src)
    if orig["outcome"] in ("error", "timeout") and not orig.get("cases"):
        row["claim"] = "does-not-build"
        continue
    fns = by_fn(orig["cases"])
    row["fns"] = row["builds"] = len(fns)
    passing = {fn for fn, vs in fns.items() if all(v == "pass" for v in vs)}
    row["passes"] = len(passing)
    stable = set(passing)
    for seed in range(1, 5):
        again = by_fn(run_on(proj, None, src, hashseed=seed).get("cases", {}))
        stable = {fn for fn in stable if again.get(fn) and all(v == "pass" for v in again[fn])}
    row["stable"] = len(stable)
    mut = mutation(proj, name)
    on_mut = run_on(proj, mut, src)
    if on_mut["outcome"] == "timeout":            # 整檔逾時：逐個函式重跑，才知道是誰殺的
        killers = set()
        for fn in stable:
            r = run_on(proj, mut, src, select=fn)
            if r["outcome"] in ("timeout", "fail", "error"):
                killers.add(fn)
    else:
        mfns = by_fn(on_mut.get("cases", {}))
        killers = {fn for fn in stable if any(v != "pass" for v in mfns.get(fn, ["error"]))}
    row["kills"] = len(killers)
    row["kept"] = sorted(killers)
    # 人審輔助：每個函式在修好版上的結果
    on_fixed = by_fn(run_on(fixed, None, src).get("cases", {}))
    for fn, vs in fns.items():
        o = "pass" if fn in passing else "red"
        x = "pass" if all(v == "pass" for v in on_fixed.get(fn, ["error"])) else "red"
        row["cells"][fn] = {("pass", "pass"): "neutral", ("pass", "red"): "LOCK",
                            ("red", "pass"): "REVEAL", ("red", "red"): "wrong"}[(o, x)]
    tree = ast.parse(src)
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name in killers and SNIFF.search(ast.get_source_segment(src, node)):
            row["sniff"].append(node.name)
    if killers:
        (out / f"test_{short.split('.')[1]}.py").write_text(keep_only(src, killers))

(out / "filter.json").write_text(json.dumps(rows, indent=1, ensure_ascii=False))
print(f"{'mutant':<32}{'claim':<12}{'fns':>4}{'pass':>6}{'stable':>8}{'kills':>7}  kept（四格）")
for r in rows:
    kept = ", ".join(f"{fn}({r['cells'][fn]})" for fn in r["kept"])
    print(f"{r['mutant']:<32}{r['claim']:<12}{r['fns']:>4}{r['passes']:>6}{r['stable']:>8}{r['kills']:>7}  {kept}")
tot = {k: sum(r[k] for r in rows) for k in ("fns", "passes", "stable", "kills")}
print(f"{'TOTAL':<32}{'':<12}{tot['fns']:>4}{tot['passes']:>6}{tot['stable']:>8}{tot['kills']:>7}")
cells = [c for r in rows for c in r["cells"].values()]
print("四格（所有函式）：", {k: cells.count(k) for k in ("neutral", "LOCK", "REVEAL", "wrong")})
print("被留下的函式中 LOCK：", sum(r["cells"][fn] == "LOCK" for r in rows for fn in r["kept"]),
      "／ REVEAL 被丟掉：", sum(v == "REVEAL" for r in rows for v in r["cells"].values()))
print("留下 mutant 數：", sum(1 for r in rows if r["kept"]), "/", len(rows),
      "；宣稱 EQUIVALENT：", [r["mutant"] for r in rows if r["claim"] == "EQUIVALENT"])
print("讀原始碼的嫌疑：", [(r["mutant"], r["sniff"]) for r in rows if r["sniff"]])
