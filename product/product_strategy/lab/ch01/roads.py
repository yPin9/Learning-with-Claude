"""把想走的路攤開：要多少錢、多久看得出來、要多相信它才打平。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data, portfolio
from pslib.fmt import pct, table

b = portfolio.bets(); cost, gm = portfolio.mid(b, "cost"), portfolio.mid(b, "annual_gm"); need = cost / (gm * 3)
ROADS = {"單店自助": ["B1"], "連鎖": ["B2", "B3"], "診所": ["B4"], "AI 收費": ["B5"], "日本（要先做 B2）": ["B2", "B6"]}
print("[每條路] 金額是萬元，取團隊估計的中間值；打平＝三年毛利剛好等於投入")
table([[k, "＋".join(v), f"{cost[v].sum():.0f}", f"{b.months_to_signal[v].max()} 個月", "、".join(pct(need[i], 0) for i in v),
        "、".join(f"{b.p_low[i]:.0%}–{b.p_high[i]:.0%}" for i in v)] for k, v in ROADS.items()],
      ["", "選項", "投入", "看得出成敗", "打平要的成功率", "團隊估的成功率"])
every = sorted({i for v in ROADS.values() for i in v})
print(f"[全部都做] {'＋'.join(every)} 要 {b.cost_low[every].sum()}～{b.cost_high[every].sum()} 萬；今年能投入的是 {data.BUDGET} 萬")
r = data.load("roadmap").set_index("item_id"); k = data.load("commitments")
ids = sorted({i for x in k.item_id for i in x.split(";")}); w = r.weeks_mid
print(f"[下一季的人] 可規劃 {data.CAPACITY} 人週；已經答應客戶的 {len(ids)} 個項目要 {w[ids].sum()} 人週；全部 {len(r)} 個項目要 {w.sum()} 人週")
S = portfolio.subsets(b.loc[every]); n = (S @ cost[every].to_numpy() <= data.BUDGET).sum()
print(f"[組合] 這 {len(every)} 個選項有 {len(S)} 種可行的搭配，放得進預算的 {n} 種")
