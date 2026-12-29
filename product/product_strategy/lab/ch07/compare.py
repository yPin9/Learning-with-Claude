"""同一個產品，換一個比較對象，剩下什麼是獨有的？能力表每一格都有訪談出處，沒有的寫不知道。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd
from pslib import data
from pslib.fmt import table

t = pd.read_csv(Path(__file__).parent / "capabilities.csv", keep_default_na=False).pivot(index="id", columns="alternative", values="can")
names = pd.read_csv(Path(__file__).parent / "capabilities.csv").drop_duplicates("id").set_index("id").capability
SETS = {"取代試算表": ["試算表＋群組"], "人資系統": ["人資套裝甲"], "排班工具": ["排班工具乙", "POS 內建丙"]}
print("[換一個比較對象] 六件客戶在意的事")
rows, wins = [], {}
for cat, alts in SETS.items():
    us, them = t["晴班"], t[alts]
    win = [i for i in t.index if us[i] == "做得到" and (them.loc[i] == "做不到").all()]
    lose = [i for i in t.index if us[i] == "做不到" and (them.loc[i] == "做得到").any()]
    wins[cat] = win; rows.append([cat, "、".join(alts), "、".join(win) or "—", "、".join(lose) or "—", len(t) - len(win) - len(lose)])
table(rows, ["把自己叫做", "客戶會拿來比的", "我們贏", "我們輸", "還不知道"])
print("  " + "；".join(f"{i} {n}" for i, n in names.items()))

d = data.load("deals"); d = d[d.result != "進行中"]; k = pd.cut(d.stores, [4, 9, 19, 99], labels=["5–9 店", "10–19 店", "20 店以上"])
print("[實際在商機裡遇到誰] 結案的連鎖商機")
seen = d.competitor.where(d.competitor != "", d.result); order = ["沒有決定", "人資套裝甲", "排班工具乙", "POS 內建丙", "贏"]
table([[b, len(g), *[(g == o).sum() for o in order]] for b, g in seen.groupby(k, observed=True)] + [["合計", len(seen), *[(seen == o).sum() for o in order]]], ["", "筆數", *order])
