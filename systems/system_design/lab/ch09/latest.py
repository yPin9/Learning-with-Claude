"""反正規化：在 parcels 存一份「最新狀態」。照收到的順序直接覆蓋，會有幾件停在舊狀態？"""
import sys

sys.path.insert(0, ".")
from sdlab import case, db
from sdlab.stats import table

RIGHT = """SELECT COUNT(*) FROM parcels p WHERE last_status IS NOT
  (SELECT status FROM events WHERE parcel_id=p.id ORDER BY occurred_at DESC, id DESC LIMIT 1)"""


def run(rule, seed):
    con = db.build(4_000, seed=seed); con.execute("ALTER TABLE parcels ADD COLUMN last_status TEXT"); con.execute("ALTER TABLE parcels ADD COLUMN last_at TEXT")
    guard = " AND (last_at IS NULL OR last_at < :at)" if rule == "比時間才覆蓋" else ""
    for p, s, at in con.execute("SELECT parcel_id, status, occurred_at FROM events ORDER BY received_at, id").fetchall():
        con.execute("UPDATE parcels SET last_status=:s, last_at=:at WHERE id=:p" + guard, dict(p=p, s=s, at=at))
    bad = con.execute(RIGHT).fetchone()[0]
    stuck = con.execute("SELECT COUNT(*) FROM parcels WHERE last_status<>'delivered'").fetchone()[0]
    return bad, stuck


rows = []
for rule in ("收到就覆蓋", "比時間才覆蓋"):
    r = [run(rule, case.SEED + i) for i in range(3)]; rows.append((rule, "、".join(str(b) for b, _ in r), "、".join(str(s) for _, s in r)))
print("每個種子 4,000 件，全部其實都已送達")
table(rows, ["同步規則", "和事件表對不上的件數（三個種子）", "停在「未送達」"], right=(1, 2))
