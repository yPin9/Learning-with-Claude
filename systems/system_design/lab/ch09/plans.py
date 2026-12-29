"""五個查詢，在現況索引與新索引下各走什麼計畫、花幾步。先列查詢，再決定索引。"""
import sys

sys.path.insert(0, ".")
from ch09.pages import locate, size, steps
from sdlab import db
from sdlab.stats import mean, table

Q = {
    "Q1 查詢頁：一件的歷程": ("SELECT status, occurred_at, location FROM events WHERE parcel_id=? ORDER BY occurred_at", (777,)),
    "Q2 API：最新狀態": ("SELECT status, occurred_at FROM events WHERE parcel_id=? ORDER BY occurred_at DESC LIMIT 1", (777,)),
    "Q3 匯入：這筆有沒有收過": ("SELECT 1 FROM events WHERE parcel_id=? AND occurred_at=? AND status=?", (777, "2026-12-20 10:00:00", "loaded")),
    "Q4 後台：最近 50 件": ("SELECT id, tracking_no, created_at FROM parcels WHERE tenant_id=? ORDER BY created_at DESC LIMIT 50", (3,)),
    "Q5 報表：某天簽收": ("SELECT parcel_id, occurred_at FROM events WHERE tenant_id=? AND status='delivered' AND occurred_at>=? AND occurred_at<?",
                   (3, "2026-12-20", "2026-12-21")),
}
NEW = ["DROP INDEX events_parcel", "DROP INDEX events_tenant",
       "CREATE INDEX events_history ON events(parcel_id, occurred_at, status, location)",
       "CREATE INDEX parcels_recent ON parcels(tenant_id, created_at)",
       "CREATE INDEX events_report ON events(tenant_id, status, occurred_at, parcel_id)"]


def main():
    con = db.build(); before = {k: (db.plan(con, *q), steps(con, *q)) for k, q in Q.items()}
    where = locate(con, "events", "events", "rowid"); by_parcel = {}
    for rid, p in con.execute("SELECT rowid, parcel_id FROM events"): by_parcel.setdefault(p, []).append(rid)
    heap = mean([len({where[r] for r in rows}) for rows in by_parcel.values()])
    old = {n: size(con, n)[1] for n in ("events", "events_parcel", "events_tenant")}
    for s in NEW: con.execute(s)
    con.execute("ANALYZE")
    for k, q in Q.items():
        print(k)
        for tag, (p, n) in (("現在", before[k]), ("新的", (db.plan(con, *q), steps(con, *q)))): print(f"  {tag} {n:>7,} 步  " + "；".join(p))
    ix = locate(con, "events", "events_history", "parcel_id, occurred_at, status, location, rowid")
    cover = mean([len({ix[r] for r in rows}) for rows in by_parcel.values()])
    print(f"[Q1 要碰幾個葉頁] 現在：表 {heap:.1f} 頁，外加索引；新的：索引 {cover:.2f} 頁，不碰表")
    print("[events 的索引] 每筆事件占多少位元組"); n = len(where)
    table([("現在", "events_parcel＋events_tenant", f"{(old['events_parcel'] + old['events_tenant']) / n:.0f}"),
           ("新的", "events_history＋events_report", f"{(size(con, 'events_history')[1] + size(con, 'events_report')[1]) / n:.0f}")], right=(2,))
    full = size(con, "events_report")[1] / n
    con.execute("DROP INDEX events_report"); con.execute("CREATE INDEX events_cod ON events(tenant_id, occurred_at, parcel_id) WHERE status='delivered'")
    print(f"[只收簽收事件的部分索引] {full:.0f} → {size(con, 'events_cod')[1] / n:.0f} 位元組；Q5 {steps(con, *list(Q.values())[4])} 步  {db.plan(con, *list(Q.values())[4])[0]}")


if __name__ == "__main__": main()
