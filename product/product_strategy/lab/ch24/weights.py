"""同一個月，用不同單位去數，每個區隔占多少。單位就是發言權。"""
import sys
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "ch07")]
from star import panel
from stores import live
from pslib import data
from pslib.fmt import pct, table

c = live(); u = panel(); u = u[u.month == data.LAST].set_index("customer_id"); c["healthy"] = u.healthy.reindex(c.index)
if c.healthy.isna().any(): sys.exit("有客戶沒有使用紀錄")
c["healthy"] = c.healthy.astype(bool); hs = c.now.where(c.healthy, 0); cols = {"付費客戶": c.now * 0 + 1, "健康客戶": c.healthy * 1, "健康客戶的店": hs, "月費": c.mrr}
print(f"[{data.LAST}，每個區隔占多少]"); table([[k, f"{x.sum():,.0f}", *[pct(x[c.segment == s].sum() / x.sum(), 0) for s in data.SEGMENTS]] for k, x in cols.items()], ["", "合計", *data.SEGMENTS])
print("  健康客戶的家數：" + "、".join(f"{s} {int(c.healthy[c.segment == s].sum())}/{int((c.segment == s).sum())}" for s in data.SEGMENTS))
top = hs.sort_values(ascending=False); print(f"[換成數店之後] 健康客戶的店有 {hs.sum():,} 家，最大的 10 家客戶占 {pct(top[:10].sum() / hs.sum(), 0)}，最大一家 {top.iloc[0]} 店")
k = c[c.segment == "連鎖"]; h = int(k.now[k.healthy].sum())
print(f"[看不到的部分] 連鎖的 {h} 店，是把「總部有發布」當成「每一店都有」。如果像 V03 剛導入時那樣，31 店裡有 8 店沒在用：{h * 23 / 31:.0f} 店；真正的數字沒有紀錄")
