"""十題預測。先只看題目：python ch37/calibration.py；填好 ch37/mine.csv（欄位 id,p）再：python ch37/calibration.py ch37/mine.csv"""
import csv
import random
import sys

sys.path.insert(0, ".")
from sdlab.stats import mean, pct


def read(path):
    with open(path, encoding="utf-8", newline="") as f: return list(csv.DictReader(f))


def brier(ps, ys): return mean([(p - y) ** 2 for p, y in zip(ps, ys)])


Q = read("ch37/questions.csv")
if len(sys.argv) < 2:
    for q in Q: print(f"{q['id']:>2}. {q['statement']}。你覺得是真的機率？")
    sys.exit()
try: mine = {r["id"]: float(r["p"]) for r in read(sys.argv[1])}
except (OSError, KeyError, ValueError) as e: print(f"ERROR 讀不懂 {sys.argv[1]}：{e}"); sys.exit(2)
if set(mine) != {q["id"] for q in Q} or not all(0 <= p <= 1 for p in mine.values()):
    print("ERROR 十題都要填，而且在 0 到 1 之間"); sys.exit(2)
ps, ys = [mine[q["id"]] for q in Q], [int(q["answer"]) for q in Q]
for q, p, y in zip(Q, ps, ys):
    print(f"  {q['id']:>2}. 你說 {p:.0%}，{'是真的' if y else '不是真的'}，扣 {(p - y) ** 2:.2f}（{q['where']}）")
print(f"Brier 分數 {brier(ps, ys):.3f}；每題都說 50% 是 0.250；越低越好")
sure = [(max(p, 1 - p), (p > .5) == bool(y)) for p, y in zip(ps, ys) if p != .5]      # 換成「你選的那一邊」的把握
for lo, hi in ((.5, .75), (.75, 1.01)):
    g = [(c, ok) for c, ok in sure if lo <= c < hi]
    if g: print(f"  把握 {lo:.0%}～{min(hi, 1):.0%}：{len(g)} 題，平均把握 {mean([c for c, _ in g]):.0%}，答對 {sum(ok for _, ok in g)} 題")
rng = random.Random(37); fair = sorted(brier(ps, [rng.random() < p for p in ps]) for _ in range(10_000))
print(f"如果你說的機率都準，十題的分數九成會落在 {pct(fair, 5):.2f}～{pct(fair, 95):.2f}")
