"""600 萬的組合：單看每一條、所有組合、入選率、預算變動、換一個假設、換一種目標。機率與金額是團隊的估計。"""
import sys
from itertools import product
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data, portfolio as P
from pslib.fmt import table

b = P.bets(); cost, p, gm = (P.mid(b, k) for k in ("cost", "p", "annual_gm")); val = P.value(b, p, gm, cost); S = P.subsets(b); ids = np.array(b.index); X = data.BUDGET
name = lambda t: "＋".join(t)
print("[九個選項] 萬元，範圍取中間；期望淨值＝成功率 × 年毛利 × 3 − 投入")
table([[i, r["name"], r.bucket, f"{cost[i]:.0f}", f"{p[i]:.1%}", f"{gm[i]:.0f}", f"{val[i]:+.0f}", f"{val[i] / cost[i]:+.1f}", f"{r.months_to_signal} 月"] for i, r in b.iterrows()], ["", "選項", "桶子", "投入", "成功率", "年毛利", "期望淨值", "每萬元", "看得出"])
fit = S[S @ cost.to_numpy() <= X]; print(f"[組合] 規則允許 {len(S)} 種，放得進 {X} 萬的 {len(fit)} 種")


def odds(t):
    """這一組三年淨值的分布（每個選項成功或失敗、彼此獨立）。回傳（淨值陣列, 機率陣列）。"""
    v, q = [], []
    for s in product([0, 1], repeat=len(t)): v.append(sum(x * gm[i] * 3 - cost[i] for x, i in zip(s, t))); q.append(np.prod([p[i] if x else 1 - p[i] for x, i in zip(s, t)]))
    return np.array(v), np.array(q)


def worst(t, share=.2):
    """最差的兩成結果，平均淨值。"""
    v, q = odds(t); o = np.argsort(v); left, tot = share, 0.0
    for i in o: w = min(left, q[i]); tot += w * v[i]; left -= w
    return tot / share


def flop(t): return float(np.prod([1 - p[i] for i in t if i != "B9"]))                             # 除了下架，其他全部失敗


print(f"[{X} 萬的前六名]"); top = P.best(b, X, top=6)
table([[name(t), f"{c:.0f}", f"{X - c:.0f}", f"{v:.0f}", f"{flop(t):.0%}", f"{(lambda o: o[1][o[0] < 0].sum())(odds(t)):.0%}", f"{worst(t):+.0f}"] for v, c, t in top], ["", "投入", "剩下", "期望淨值", "要花錢的全失敗", "三年賠錢", "最差兩成平均"])
every = [tuple(ids[s]) for s in fit if s.any()]
print("[換一種目標，600 萬以內的第一名] " + "；".join(f"{n}：{name(max(every, key=f))}" for n, f in (("期望淨值最高", lambda t: val[list(t)].sum()), ("要花錢的全失敗機會最低", lambda t: -flop(t)), ("最差兩成最不慘", worst), ("半年內看得出來、期望淨值最高", lambda t: val[list(t)].sum() if b.months_to_signal[list(t)].max() <= 5 else -9e9))))
rate = P.pick_rate(b, X); print("[入選率] 範圍內抽 2,000 次、各解一次：" + "、".join(f"{k} {v:.0%}" for k, v in sorted(rate.items(), key=lambda x: -x[1])))
print("[預算換一個數字]"); table([[f"{B} 萬", name(t), f"{c:.0f}", f"{v:.0f}", f"{P.pick_rate(b, B, 800)['B2']:.0%}", f"{P.pick_rate(b, B, 800)['B5']:.0%}"] for B in range(400, 901, 100) for v, c, t in P.best(b, B)], ["", "第一名", "投入", "期望淨值", "B2 入選", "B5 入選"])

print("[把 B5 的年毛利改成前面章節算過的] Ch 14：全部買、沒人走、同一天改價是一年 238 萬；原本的範圍是 60–420")
u = b.copy(); u[["annual_gm_low", "annual_gm_high"]] = u[["annual_gm_low", "annual_gm_high"]].astype(float); u.loc["B5", ["annual_gm_low", "annual_gm_high"]] = [0, 238]; r2 = P.pick_rate(u, X)
print("  前三名：" + "；".join(f"{name(t)}（投入 {c:.0f}，{v:.0f}）" for v, c, t in P.best(u, X, top=3))); print(f"  入選率 B5 {rate['B5']:.0%} → {r2['B5']:.0%}、B1 {rate['B1']:.0%} → {r2['B1']:.0%}、B2 {rate['B2']:.0%} → {r2['B2']:.0%}")
print("[要改多少，B2 才會掉出第一名] 用改過的 B5，其他不動：" + "、".join(f"成功率 {q:.1%} 時第一名是 {name(P.best(u.assign(p_low=u.p_low.where(u.index != 'B2', q), p_high=u.p_high.where(u.index != 'B2', q)), X)[0][2])}" for q in (.575, .55, .45, .3)))
print("[平均撒] 九個選項各給 " + f"{X / 9:.0f} 萬，占最低投入的比例：" + "、".join(f"{i} {min(1, X / 9 / b.cost_low[i]):.0%}" for i in ids))
less = b.drop("B2"); has = any(row[list(less.index).index("B6")] for row in P.subsets(less)); print("[邊界] 把 B2 從清單拿掉，B6（日本）還選得到嗎：" + ("可以" if has else "不行，它要先有 B2"))
if has: sys.exit("相依規則失效：B6 沒有 B2 也選得到")
try: P.best(b, 40)[0]; print(f"[邊界] 預算 40 萬時的第一名：{name(P.best(b, 40)[0][2]) or '什麼都不選'}，因為最便宜的 B9 也要 {cost['B9']:.0f} 萬")
except IndexError: sys.exit("沒有解的時候程式壞掉了")
