"""「如果不能再用了」問卷：總分、區間、換母體、把離開的人算進來，以及隨便丟掉幾群也會變高的分數。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data
from pslib.fmt import pct, table

p = data.load("pmf_survey"); c = data.customers(); live = c[~c.churned]; p["yes"] = p.if_gone == "非常失望"; S = data.SEGMENTS
if not set(p.segment) == set(S): sys.exit("問卷的區隔和客戶的區隔對不上")
def ci(x, n):                                                # 調整 Wald，z² = 3.84
    if n == 0: raise ValueError("沒有份數，不能算比例")
    m = n + 3.84; q = (x + 1.92) / m; w = 1.96 * (q * (1 - q) / m) ** .5; return f"{pct(max(0, q - w), 0)}–{pct(min(1, q + w), 0)}"
def line(name, d): x, n = int(d.yes.sum()), len(d); return [name, n, pct((d.if_gone == "不會失望").mean(), 0), pct((d.if_gone == "有點失望").mean(), 0), pct(x / n, 0), ci(x, n)]
print("[如果明天不能再用晴班，你會多失望]"); table([line("全部", p), *[line(s, p[p.segment == s]) for s in S]], ["", "份數", "不會", "有點", "非常失望", "95% 區間"])

rate = {s: p[p.segment == s].yes.mean() for s in S}; nl = live.segment.value_counts(); na = c.segment.value_counts()
print("[誰回了問卷] 份數 ÷ 現有家數"); print("  " + "、".join(f"{s} {pct((p.segment == s).sum() / nl[s], 0)}（{(p.segment == s).sum()}/{nl[s]}）" for s in S))
w = sum(rate[s] * nl[s] for s in S)
print(f"[照現有客戶的組成加權] {pct(p.yes.mean(), 1)} → {pct(w / nl.sum(), 1)}")
print("[把離開的人放回分母] 假設已離開的客戶全部是「不會失望」"); rows = [[s, na[s], nl[s], pct(rate[s], 0), pct(rate[s] * nl[s] / na[s], 0)] for s in S]
table([["全部", na.sum(), nl.sum(), pct(w / nl.sum(), 0), pct(w / na.sum(), 0)], *rows], ["", "來過", "還在", "只問還在的（全部已加權）", "放回離開的人"])

print("[產品一行沒改，換一個母體]")
for name, keep in [("全部", S), ("拿掉單店", S[1:]), ("只留連鎖與診所", S[2:])]: d = p[p.segment.isin(keep)]; print(f"  {name}：{int(d.yes.sum())}/{len(d)} ＝ {pct(d.yes.mean(), 0)}，區間 {ci(int(d.yes.sum()), len(d))}")
r = np.random.default_rng(18); y = p.yes.to_numpy(); up, back = [], []
for _ in range(2000):                                        # 標籤是亂貼的：八群，留下分數較高的四群；再拿同樣四群的「下一批人」來問
    g = r.integers(0, 8, len(y)); sc = np.array([y[g == k].mean() if (g == k).any() else 0 for k in range(8)]); top = np.argsort(sc)[4:]
    k = np.isin(g, top); up.append(y[k].mean()); back.append(r.choice(y, k.sum()).mean())
print(f"[亂貼標籤] 197 人隨機分成八群，留下分數高的四群：平均 {pct(np.mean(up), 0)}，有 {pct(np.mean(np.array(up) >= .4), 0)} 的機會過 40%；同樣四群再問下一批人：平均 {pct(np.mean(back), 0)}")
k = p[p.segment == "連鎖"]; print("[連鎖 21 份，依誰答的] " + "、".join(f"{n} {int(d.yes.sum())}/{len(d)}（{ci(int(d.yes.sum()), len(d))}）" for n, d in [("總部", k[k.role == "總部"]), ("老闆與店長", k[k.role != "總部"])]))
print("[40 份問卷剛好 40% 的區間] " + ci(16, 40))
