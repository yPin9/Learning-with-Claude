"""產生虛構公司「鐘聲」的資料。固定種子，重跑結果逐位元組相同。用法：python practice-c/gen.py 輸出資料夾"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

MONTHS = [f"{y}-{m:02d}" for y in (2024, 2025, 2026) for m in range(1, 13)][6:]      # 2024-07 到 2026-12，30 個月
END = len(MONTHS) - 1; Y26 = MONTHS.index("2026-01"); GROUPBUY = MONTHS.index("2026-09")
NEW = {"個人教室": (8, 17), "補習班": (4, 13), "連鎖體系": (.4, 1.1)}                  # 每月新客：第一個月、最後一個月
LEAVE = {"個人教室": .058, "補習班": .014, "連鎖體系": .010}
CHANNEL = {"個人教室": (.82, .18, 0), "補習班": (.45, .25, .3), "連鎖體系": (0, .1, .9)}   # 廣告、介紹、業務


def fee(r, kind, branches):
    if kind == "個人教室": return 490
    if kind == "補習班": return int(r.choice([1290, 1690, 2190], p=[.45, .35, .2]))
    return 1100 * branches


def main(out):
    r = np.random.default_rng(46); cs, rows = [], []
    def add(kind, start, note="", branches=None):
        b = branches or (int(r.integers(4, 11)) if kind == "連鎖體系" else 1)
        ch = "公會團購" if note else str(r.choice(["廣告", "介紹", "業務"], p=CHANNEL[kind]))
        base = fee(r, kind, b); life = int(r.geometric(LEAVE[kind] * r.uniform(.6, 1.4)))
        if note: life = max(life, 6)                                                       # 團購一次付半年，合約內走不了
        if branches: life = 999
        end = start + life; m = np.zeros(END + 1)
        for t in range(start, min(end, END + 1)):
            if t > start:
                if kind == "連鎖體系" and r.random() < (.8 if branches else .05): b += int(r.integers(1, 3)) if branches else 1; base = 1100 * b
                if kind == "補習班" and r.random() < .022 and base < 2190: base += 500        # 升級到學生數較多的級距
                if kind == "補習班" and r.random() < .006 and base > 1290: base -= 400
            m[t] = round(base * (.5 if note and t - start < 6 else 1))
        i = len(cs) + 1; cs.append((i, kind, branches or (b if kind != "連鎖體系" else int(m[start] / 1100)), ch, MONTHS[start], MONTHS[end] if end <= END else "")); rows.append([i, *m.astype(int)])
    add("連鎖體系", 3, branches=9)                                                         # 最大的那一家
    for t in range(END + 1):
        for k, (a, z) in NEW.items():
            for _ in range(int(r.poisson(a + (z - a) * t / END))): add(k, t)
        if t == GROUPBUY:
            for k in r.choice(["個人教室", "補習班"], 84, p=[.7, .3]): add(str(k), t, "團購")
    out = Path(out); out.mkdir(parents=True, exist_ok=True); w = lambda d, n: d.to_csv(out / f"{n}.csv", index=False, lineterminator="\n")
    c = pd.DataFrame(cs, columns=["customer_id", "kind", "branches", "channel", "start_month", "end_month"]); m = pd.DataFrame(rows, columns=["customer_id", *MONTHS]); w(c, "customers"); w(m, "mrr")
    sp = [(MONTHS[t], item, int(round(v * (1 + r.normal(0, .06)), -2))) for t in range(END + 1) for item, v in
          (("廣告", 60_000 + 2_600 * t), ("業務薪資與獎金", 70_000 if t < 16 else 120_000), ("行銷薪資", 56_000), ("到府設定", 18_000 + 900 * t))]
    sp += [(MONTHS[GROUPBUY], "公會團購活動費", 180_000)]
    w(pd.DataFrame(sorted(sp), columns=["month", "item", "amount"]), "spend")
    live = c[c.end_month == ""]; age = END - live.start_month.map(MONTHS.index); sv = []
    for i, k, a, ch in zip(live.customer_id, live.kind, age, live.channel):
        if r.random() > {"個人教室": .24, "補習班": .42, "連鎖體系": .6}[k]: continue
        hot = {"個人教室": .17, "補習班": .46, "連鎖體系": .3}[k] + (.12 if a >= 12 else -.06); u = r.random()
        sv.append((i, k, a, "非常失望" if u < hot else "有點失望" if u < hot + .4 else "不會失望"))
    w(pd.DataFrame(sv, columns=["customer_id", "kind", "months_used", "answer"]), "survey")
    ai = []
    for i, k in zip(live.customer_id, live.kind):
        if r.random() > {"個人教室": .06, "補習班": .3, "連鎖體系": .7}[k]: continue
        now = int(m.set_index("customer_id").loc[i, MONTHS[-1]]); cost = float(np.exp(r.normal(np.log(75), 1.35)))
        ai.append((i, 300, round(cost, 1)))
    w(pd.DataFrame(ai, columns=["customer_id", "addon_fee", "model_cost"]), "ai_addon")


if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parent / "data")
