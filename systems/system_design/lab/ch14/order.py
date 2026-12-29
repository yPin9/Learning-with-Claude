"""晚到與亂序的事件，要不要更新「目前狀態」。三條規則各在什麼情況下會錯。"""
import sys
from datetime import datetime, timedelta

sys.path.insert(0, ".")
from sdlab import db
from sdlab.stats import table

RANK = {s: i for i, s in enumerate(db.FLOW)}; at = datetime.fromisoformat
# 允許的回頭路：配送失敗，貨回到配送站，再出門一次。其他往回走的只收進歷程，不改目前狀態
BACK = {("out_for_delivery", "failed"), ("failed", "at_dest_hub"), ("failed", "out_for_delivery")}


def parcels(con):
    """每件的事件 [(狀態, 發生, 收到)]，照發生的真實順序。"""
    out = {}
    for p, s, o, r in con.execute("SELECT parcel_id, status, occurred_at, received_at FROM events ORDER BY parcel_id, occurred_at, id"): out.setdefault(p, []).append((s, at(o), at(r)))
    return out


def normal(ps): return {p: (ev, ev[-1][0]) for p, ev in ps.items()}


def wrong_clock(ps):
    """每 20 件有 1 件的「已送達」把台灣時間當成 UTC 再換一次，發生時間早了八小時。"""
    return {p: ([(s, o - timedelta(hours=8) if s == "delivered" and p % 20 == 0 else o, r) for s, o, r in ev], ev[-1][0]) for p, ev in ps.items()}


def failed_try(ps):
    """每 20 件有 1 件沒送成：失敗之後回到配送站，還沒再出門。正確的目前狀態是「抵達配送站」。"""
    out = {}
    for p, ev in ps.items():
        if p % 20 == 0: _, o, r = ev[-1]; h = timedelta(hours=1); ev = ev[:-1] + [("failed", o, r), ("at_dest_hub", o + h, o + h + (r - o) / 2)]
        out[p] = (ev, ev[-1][0])
    return out


def last_received(cur, new): return True
def later(cur, new): return new[1] > cur[1]
def forward(cur, new): return RANK.get(new[0], -1) > RANK.get(cur[0], -1)


def machine(cur, new): return RANK.get(new[0], -1) > RANK.get(cur[0], -1) if (cur[0], new[0]) not in BACK else new[1] > cur[1]


def fold(events, rule):
    cur = None
    for e in events:
        if cur is None or rule(cur, e): cur = e
    return cur[0]


def on_arrival(rule): return lambda ev: fold(sorted(ev, key=lambda e: e[2]), rule)       # 收到一筆就決定要不要改
def replay(ev): return fold(sorted(ev, key=lambda e: e[1]), machine)                     # 每次都把整段歷程照發生時間重走一遍


if __name__ == "__main__":
    ps = parcels(db.build()); worlds = {"正常，會亂序": normal(ps), "5% 時鐘錯八小時": wrong_clock(ps), "5% 沒送成，退回配送站": failed_try(ps)}; rows = []
    for name, rule in (("後收到的蓋掉先收到的", on_arrival(last_received)), ("發生時間較晚才蓋", on_arrival(later)), ("只准往前走", on_arrival(forward)),
                       ("狀態機，收到一筆判斷一次", on_arrival(machine)), ("狀態機，整段歷程重走", replay)):
        rows.append((name, *(f"{sum(rule(ev) != truth for ev, truth in w.values()):,}" for w in worlds.values())))
    n = sum([e[2] for e in ev] != sorted(e[2] for e in ev) for ev in ps.values())
    print(f"[{len(ps):,} 件包裹，{n / len(ps):.0%} 至少有一筆亂序收到] 最後「目前狀態」是錯的有幾件")
    table(rows, ["規則", *worlds], right=(1, 2, 3))
