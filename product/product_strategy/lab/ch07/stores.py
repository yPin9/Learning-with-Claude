"""每家客戶現在有幾店、有沒有買出勤加購。資料沒有這兩欄，用月費反推，再和財務用的出勤月費核對。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pslib import data
from pslib.fmt import pct, table

LIST, ATT = {"入門": 890, "標準": 1490, "連鎖": 1200}, 300      # 每店每月牌價


def live():
    c = data.customers().set_index("customer_id"); e = data.load("mrr_events"); new = e[e.type == "new"].set_index("customer_id").mrr_delta
    unit = c.plan.map(LIST) * (1 - c.discount); extra = new * (1 + c.promo) / c.stores - unit      # 開年半價的首月是半價，還原後再比
    c["att"] = (extra > ATT / 2) | c.index.isin(e[e.cause == "加購出勤"].customer_id)
    c["mrr"] = data.mrr_matrix()[data.LAST]; c = c[~c.churned].copy()
    c["now"] = c.mrr / (c.plan.map(LIST) * (1 - c.discount) + ATT * c.att); off = (c.now - c.now.round()).abs().max(); c["now"] = c.now.round().astype(int)
    real = int(data.load("attendance_mrr").mrr.iloc[-1]); got = int((c.now * c.att).sum() * ATT)
    if off > .01 or got != real: sys.exit(f"反推失敗：店數不是整數（差 {off:.2f}），或出勤月費 {got:,} 對不上財務的 {real:,}")
    return c


if __name__ == "__main__":
    c = live(); print(f"[反推核對] 出勤月費 {int((c.now * c.att).sum() * ATT):,} 元，和財務表一致")
    table([[s, len(g), g.now.sum(), f"{g.mrr.sum() / g.now.sum():,.0f}", g.att.sum(), pct(g.att.mean(), 0)] for s in data.SEGMENTS for g in [c[c.segment == s]]],
          ["", "客戶", "現在店數", "每店月費", "有買出勤的", "占"])
