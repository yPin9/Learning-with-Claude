"""十題粗估。互動：uv run python ch39/numbers.py；改考卷：--answers 檔案.csv（欄位 id,guess）
容差是一個量級，但另外看有沒有站錯邊：有些數字差一倍，決定就反過來。"""
import argparse
import csv
import sys

sys.path.insert(0, ".")
from sdlab.stats import table, width

TRUTH = {1: 6e6 / 30 * 8 / 86_400, 2: 1e8 / 86_400, 3: 1.6e6 * 4 * .15 / 3_600, 4: 1_000 * 1e3 * 86_400 * 365 / 1e12, 5: 200 * .05,
         6: 1e7 * 200e3 / 1e12, 7: 1e12 * 8 / 1e9 / 3_600, 8: 62 ** 6, 9: 30 * 24 * 60 * .001, 10: 5e6 * 500 * 730 * 3 / 1e12}


def show(x): return f"{x:.1e}" if x >= 1e6 else f"{x:,.0f}" if x >= 100 else f"{x:.2g}"


def judge(truth, guess, line=None):
    """回傳 (差幾倍, 評語)。沒寫、寫 0 或負數不算答對，也不算接近。"""
    if not guess or guess <= 0: return None, "沒作答"
    off = max(truth / guess, guess / truth)
    if off > 10: return off, "差超過一個量級"
    if line and (truth > line) != (guess > line): return off, "量級對，決定錯"
    return off, "可以" if off <= 3 else "量級對，偏粗"


def number(text):
    try: return float(text)
    except (TypeError, ValueError): return None


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--answers"); a = a.parse_args()
    Q = list(csv.DictReader(open("ch39/numbers.csv", encoding="utf-8"))); assert {int(q["id"]) for q in Q} == set(TRUTH)
    if a.answers: given = {int(r["id"]): number(r["guess"]) for r in csv.DictReader(open(a.answers, encoding="utf-8"))}
    else: given = {int(q["id"]): number(input(f"{q['id']}. {q['question']}\n   > ")) for q in Q}
    if not any(given.values()): print("ERROR 一題都沒有作答"); sys.exit(2)
    rows, bad = [], 0
    for q in Q:
        i = int(q["id"]); g = given.get(i); off, say = judge(TRUTH[i], g, number(q["line"])); bad += say not in ("可以", "量級對，偏粗")
        rows.append((i, show(g) if g else "－", show(TRUTH[i]), f"{off:.1f} 倍" if off else "－", say + (f"（{q['meaning']}）" if say == "量級對，決定錯" else "")))
    table(rows, ["題", "寫的", "算的", "差", "評語"], right=(1, 2, 3))
    print(f"十題裡有 {bad} 題要重算"); sys.exit(1 if bad else 0)
