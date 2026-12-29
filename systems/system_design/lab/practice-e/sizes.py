"""設計文件裡的數字從這裡來。用法：python practice-e/sizes.py [匯入 發送]…　例：python practice-e/sizes.py 1 1 3 3
沿用 ch13.split 的流體模型：匯入一直在跑（沒有班次）、工作者平分工作、供應商沒有限流。"""
import sys
from functools import lru_cache

sys.path.insert(0, ".")
from ch06 import burst
from ch13 import split
from ch14 import crash
from sdlab import case
from sdlab.stats import table


def alone():
    """六月檔期，只有現在的客戶。形狀同 split.june()，拿掉大象。"""
    base = burst.ours(case.ELEPHANT["first_peak"]) / case.DAYS * case.EVENTS_PER_PARCEL
    return [base * k * h for k in [*burst.LIFT, 1, 1, 1, 1, 1] for h in case.HOURLY]


FLOWS = {"INC-10": lambda: [int(r["events"]) for r in burst.november()], "六月自己": alone, "六月加大象": split.june}


@lru_cache(None)
def flow(name): return tuple(split.minutes(FLOWS[name]()))


@lru_cache(None)
def lag(name, importers, senders):
    """(狀態最多晚幾分, 收到通知最多晚幾分)。importers=None 是現在的同步做法。"""
    if importers is None: w = max(split.stage(flow(name), lambda i: split.SYNC)[1]); return w, w
    a, _, z = split.run(flow(name), importers, senders); return a, z


def waiting(rate_at, day=1440):
    """平日 20 點起，發送端照 rate_at(第幾分鐘) 的速度送，待送表最多積到幾則。"""
    hourly = [case.PARCELS_PER_MONTH / case.DAYS * case.EVENTS_PER_PARCEL * h for _ in range(3) for h in case.HOURLY]
    done, _ = split.stage(split.minutes(hourly), lambda i: split.IMPORT); left = top = 0.0
    for i, d in enumerate(done): left += d * split.PER_EVENT; left -= min(left, rate_at(i - day - 1200) * 60); top = max(top, left)
    return top


def main(argv):
    sizes = [tuple(map(int, argv[i:i + 2])) for i in range(0, len(argv), 2)] or [(1, 1), (1, 3), (2, 2), (3, 3)]
    rows = [(n, "同步" if a is None else a, "－" if a is None else b, *(f"{x:.0f}" for x in lag(n, a, b))) for n in FLOWS for a, b in [(None, None), *sizes]]
    print("[晚幾分鐘]"); table(rows, ["情境", "匯入", "發送", "狀態最多晚 分", "收到通知最多晚 分"], right=(1, 2, 3, 4))
    stop = waiting(lambda t: 0 if 0 <= t < 40 else split.SEND)
    print(f"[供應商停 40 分鐘，平日 20 點] 待送表積到 {stop:,.0f} 則；恢復後，不算新進來的，一個發送工作者要送 {stop / split.SEND / 60:.0f} 分鐘")
    print(f"[同一筆交易，5,000 則，搬運途中會當機] 漏 {crash.run(**crash.WAYS[2][1])[1]} 則，送兩次的 {crash.run(**crash.WAYS[2][1])[2]} 則")


if __name__ == "__main__": main(sys.argv[1:])
