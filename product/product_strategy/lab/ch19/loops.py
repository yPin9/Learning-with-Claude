"""轉介占多少，和轉介這個迴圈轉不轉得動，是兩個問題。前半看占比與係數，後半只看診所。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); N = len(data.MONTHS); r = c[c.channel == "轉介"]
if r.empty: sys.exit("沒有任何轉介客戶，這份資料回答不了這個問題")
def base(g, i): return int(((g.start_i < i) & ~(g.churn_i < i)).sum())            # 第 i 個月月初的客戶數
def period(g, a, b):                                                            # 期間內：新客、轉介、客戶月數、離開
    new = g[(g.start_i >= a) & (g.start_i < b)]; cm = sum(base(g, i) for i in range(a, b))
    return len(new), int((new.channel == "轉介").sum()), cm, int(((g.churn_i >= a) & (g.churn_i < b)).sum())
print("[2026 年的轉介] 「帶來」與「離開」都是每 100 家客戶、每個月"); rows = []
for s in data.SEGMENTS:
    g = c[c.segment == s]; new, ref, cm, lost = period(g, N - 12, N); q = ref / cm; S = cohorts.survival(g, 24)[:-1].sum()
    rows.append([s, new, ref, pct(ref / new, 0), f"{cm / 12:.0f}", f"{q * 100:.1f} 家", f"{lost / cm * 100:.1f} 家", f"{q * S:.2f} 家"])
table(rows, ["", "新客", "其中轉介", "占比", "平均客戶數", "帶來", "離開", "一家在 24 個月內帶來"])

g = c[c.segment == "診所"]; half = [(f"{y} {n}半年", 12 * k + o, 12 * k + o + 6) for k, y in enumerate((2024, 2025, 2026)) for n, o in (("上", 0), ("下", 6))]
P = [(n, *period(g, a, b)) for n, a, b in half]; last = P[-3:]; q = sum(p[2] for p in last) / sum(p[3] for p in last)
print("[診所：客戶變多，轉介有沒有跟著變多]")
table([[p[0], f"{p[3] / 6:.0f}", p[1], p[2], f"{p[2] / p[3] * 100:.1f}", f"{q * p[3]:.0f}" if p in last else "—"] for p in P], ["", "平均客戶數", "新客", "其中轉介", "每 100 家每月帶來", "係數固定時應有"])
obs = np.array([p[2] for p in last]); w = np.array([p[3] for p in last], float); e = obs.sum() * w / w.sum(); stat = lambda x: ((x - e) ** 2 / e).sum(-1)
sim = np.random.default_rng(19).multinomial(obs.sum(), w / w.sum(), 20000)
print(f"  最近三個半年共 {obs.sum()} 家。如果每家客戶帶人的機率固定，差距這麼大的機會是 {pct((stat(sim) >= stat(obs)).mean(), 1)}")
print(f"  {len(g[g.channel == '轉介'])} 家轉介診所裡，現在還在、打得到電話的有 {int((~g[g.channel == '轉介'].churned).sum())} 家；資料裡沒有「誰介紹的」這一欄")

new, ref, cm, lost = P[-1][1] + P[-2][1], P[-1][2] + P[-2][2], P[-1][3] + P[-2][3], P[-1][4] + P[-2][4]; other, h = (new - ref) / 12, lost / cm; n0 = int((~g.churned).sum())
print(f"[診所往後 24 個月] 從 {n0} 家出發；其他通路每月 {other:.1f} 家、月流失 {pct(h)}，照 2026 年"); rows = []
for name, k, fix in [("一：係數固定在 2025 下半年", P[3][2] / P[3][3], 0), ("二：係數固定在 2026 下半年", P[-1][2] / P[-1][3], 0), ("三：每月固定幾家，跟客戶數無關", 0, ref / 12), ("四：轉介明天停掉", 0, 0)]:
    n, got = float(n0), 0.0
    for _ in range(24): x = n * k + fix; got += x; n = n * (1 - h) + x + other
    rows.append([name, f"{got:.0f}", f"{n:.0f}"])
table(rows, ["假設", "轉介帶來", "24 個月後家數"])
