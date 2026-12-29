"""檢查稽核報告：該有的段落、編號對得回發現表、小樣本附區間、請求可以被決定。
用法：uv run python practice-c/check_report.py 目錄　有問題時 exit 1。它不判斷前五項選得對不對。"""
import csv
import re
import sys
from pathlib import Path

import numpy as np
from scipy import stats

HERE = Path(__file__).parent
LAB = HERE.parent
sys.path.insert(0, str(LAB / "ch06"))
from interval import adjusted

D = Path(sys.argv[1])
rows = lambda p: list(csv.DictReader(open(p, encoding="utf-8-sig")))
found = {r["id"]: r for r in rows(D / "findings.csv")}
effort = {r["id"]: r["effort_days"] for r in rows(LAB / "data/backlog.csv")}
sus = [2.5 * sum((int(r[f"q{k}"]) - 1) if k % 2 else (5 - int(r[f"q{k}"])) for k in range(1, 11)) for r in rows(LAB / "data/sus.csv") if r["version"] == "v1"]
text = (D / "report.md").read_text(encoding="utf-8")
parts = re.split(r"^## (.+)$", text, flags=re.M)
sec = {k.strip(): v.strip() for k, v in zip(parts[1::2], parts[2::2])}
items = lambda t: [ln for ln in sec.get(t, "").splitlines() if re.match(r"- |\d+\. ", ln)]
IDS = lambda s: re.findall(r"〔(F-\d+)〕", s)
bad = []

for t in ("結論", "範圍與方法", "前五項", "機器與人各找到什麼", "限制", "給 PO 的決定請求", "給 CTO 的決定請求", "不建議做的事"):
    if not sec.get(t):
        bad.append(f"缺「{t}」或內容是空的")
if ghost := sorted(set(IDS(text)) - set(found)):
    bad.append(f"{'、'.join(ghost)} 不在發現表裡")
if (n := re.search(r"找到 ?(\d+) ?項", sec.get("結論", ""))) is None or int(n[1]) != len(found):
    bad.append(f"結論要寫「找到 {len(found)} 項」，和發現表的列數一致")

top = items("前五項")
if len(top) != 5:
    bad.append(f"前五項有 {len(top)} 項")
for ln in top:
    ids = [i for i in IDS(ln) if i in found]
    if not ids:
        bad.append(f"前五項有一項對不到發現表：{ln[:16]}…")
        continue
    real = max(found[i]["severity"] for i in ids)
    if (m := re.search(r"嚴重度 ?(\d)", ln)) is None or m[1] != real:
        bad.append(f"{ids[0]} 的嚴重度要寫 {real}，和發現表一致")
if skip := [i for i, r in found.items() if r["severity"] == "4" and i not in IDS(text)]:
    bad.append(f"嚴重度 4 的 {'、'.join(skip)} 在報告裡沒有交代")

for m in re.finditer(r"(?<![\d/])(\d)/8(?!\d)(?:[^，。；\n（]{0,6}（(\d+)～(\d+)%）)?", text):
    lo, hi = (round(100 * x) for x in adjusted(int(m[1]), 8))
    if (m[2], m[3]) != (str(lo), str(hi)):
        bad.append(f"{m[1]}/8 後面要附區間（{lo}～{hi}%）")
if "SUS" in text:
    lo, hi = stats.t.interval(0.95, len(sus) - 1, np.mean(sus), stats.sem(sus))
    if f"{np.mean(sus):.1f}（95% 區間 {lo:.1f}～{hi:.1f}" not in text:
        bad.append(f"SUS 要寫成「{np.mean(sus):.1f}（95% 區間 {lo:.1f}～{hi:.1f}…）」")
for m in re.finditer(r"[\d.]+% ?的?(使用者|受測者|參與者|人)|共有 ?\d+ ?(個|項)問題|所有使用者都|證明了", text):
    bad.append(f"「{m[0]}」說得比證據多")
if "合成" not in sec.get("限制", ""):
    bad.append("「限制」沒有說資料是合成的")

for b, d in re.findall(r"(BL-\d\d)（(\d+) ?人日）", text):
    if effort.get(b) != d:
        bad.append(f"{b} 在 backlog 是 {effort.get(b, '不存在')} 人日，報告寫 {d}")
for t in ("給 PO 的決定請求", "給 CTO 的決定請求"):
    for ln in items(t):
        if not IDS(ln):
            bad.append(f"「{t}」有一條沒有連到發現：{ln[2:16]}…")
        if not re.search(r"2026-\d\d-\d\d", ln):
            bad.append(f"「{t}」有一條沒有期限：{ln[2:16]}…")
if sum("因為" in ln for ln in items("不建議做的事")) < 2:
    bad.append("「不建議做的事」至少兩條，每條寫「因為」")
size = len(re.sub(r"\s", "", text))
if size > 1800:
    bad.append(f"{size} 字，超過兩頁（1800 字）")

print(f"{D}/report.md：{size} 字、{len(found)} 項發現、{len(top)} 項優先")
for b in bad:
    print(f"  ✗ {b}")
print("  PASS" if not bad else f"  FAIL：{len(bad)} 個問題")
sys.exit(1 if bad else 0)
