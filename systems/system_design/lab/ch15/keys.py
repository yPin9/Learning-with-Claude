"""同一批資料，用四種鍵切開：五個存取模式各要翻幾份？最大的一份有多大？
簡化：只算每月件數，沒有算每家店尖峰不同時；「要翻幾份」看的是條件認不認得鍵，和資料實際落在哪裡無關。"""
import csv
import sys

sys.path.insert(0, ".")
from sdlab import case, sharding
from sdlab.stats import stable_hash, table

MONTHS, BUCKETS, BIG = 28, 16, 100_000                   # 每月超過 BIG 件的租戶才拆桶
ELEPHANT = case.ELEPHANT["parcels_per_month"]
# 每個存取模式（Ch 9 的 Q1～Q5）進到事件表時，手上已經知道什麼。查詢頁先用單號找到包裹那一列，所以三樣都知道
KNOWN = {"Q1 歷程": {"parcel", "tenant", "month"}, "Q2 最新": {"parcel", "tenant", "month"}, "Q3 查重": {"parcel", "tenant", "month"},
         "Q4 最近50件": {"tenant"}, "Q5 某天簽收": {"tenant"}}


def tenants():
    with open("data/tenants.csv", encoding="utf-8") as f: return {r["tenant_id"]: int(r["parcels_per_month"]) for r in csv.DictReader(f)}


def touch(scheme, known, n):
    """要翻幾份。不認得鍵就全翻；拆桶的大租戶只知道租戶時，要翻它的每一桶。"""
    if scheme == "租戶＋桶": return 1 if {"tenant", "parcel"} <= known else min(BUCKETS, n) if "tenant" in known else n
    return 1 if {"包裹": "parcel", "租戶": "tenant", "建單月份": "month"}[scheme] in known else (MONTHS if scheme == "建單月份" else n)


def tenant_load(volumes, n): return sharding.loads({t: sharding.by_hash(t, n) for t in volumes}, volumes, n)


def bucket_load(volumes, n):
    """大租戶平均分到 BUCKETS 桶，每一桶各自雜湊；小租戶不拆。"""
    parts = {(t, b): v / k for t, v in volumes.items() for k in [BUCKETS if v > BIG else 1] for b in range(k)}
    return sharding.loads({p: stable_hash(f"{p[0]}#{p[1]}") % n for p in parts}, parts, n)


def elephant_range(base, n):
    """大象落在哪一份是編號決定的運氣。n 種落法全部算一次，回傳最好與最壞。"""
    all_ = [sharding.skew([x + (ELEPHANT if i == j else 0) for i, x in enumerate(base)]) for j in range(n)]
    return min(all_), max(all_)


def main():
    v = tenants(); n = 16
    if len(v) != case.TENANTS: raise SystemExit(f"tenants.csv 應有 {case.TENANTS} 家，讀到 {len(v)}")
    print(f"[要翻幾份] 事件切成 {n} 份（月份是 {MONTHS} 份）；數字是最多要翻的份數")
    rows = [(s, *(touch(s, k, n) for k in KNOWN.values()), "丟掉 1 份" if s == "建單月份" else f"{n} 份各刪一部分") for s in ("包裹", "租戶", "租戶＋桶", "建單月份")]
    table(rows, ["切的鍵", *KNOWN, "刪掉一個月"], right=range(1, 6))
    print("[最大的一份是平均的幾倍]")
    big = sum(x > BIG for x in v.values()); out = []
    for m in (8, 16, 64):
        base = tenant_load(v, m); lo, hi = elephant_range(base, m); w = dict(v, elephant=ELEPHANT)
        out.append((m, f"{sharding.skew(base):.1f}", f"{lo:.1f}～{hi:.1f}", f"{ELEPHANT / sum(w.values()) * m:.1f}", f"{sharding.skew(bucket_load(v, m)):.1f}", f"{sharding.skew(bucket_load(w, m)):.1f}"))
    table(out, ["切幾份", "租戶雜湊", "加大象", "理論下限", f"大租戶拆 {BUCKETS} 桶", "拆桶加大象"], right=range(6))
    print(f"  拆桶的門檻：每月超過 {BIG:,} 件，現在有 {big} 家；加大象後它一家占 {ELEPHANT / (sum(v.values()) + ELEPHANT):.0%}")
    grow = [case.MONTH_START + (case.MONTH_NOW - case.MONTH_START) * i / (MONTHS - 1) for i in range(MONTHS)]
    print(f"[照月份切] 最大的月份是平均的 {sharding.skew(grow):.1f} 倍，但新事件幾乎全部寫進最近一兩份")


if __name__ == "__main__": main()
