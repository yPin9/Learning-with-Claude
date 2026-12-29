"""積壓的時候先做哪一則。情境：2027-06-18 壞情況，匯入兩個工作者、發送只有一個，通知塞住。
每分鐘一格；三種通知各占三分之一。能力一樣，只換順序。"""
import sys

sys.path.insert(0, ".")
from ch13 import split
from sdlab.stats import human, table

DAY = range(1440, 2880)                 # 06-18 當天排入的通知
CAP = split.SEND * 60


def serve(arrivals, pick, expire=None):
    """arrivals: {種類: [每分鐘幾則]}。pick(隊伍, 現在) 回傳下一批要做的 (種類, 分鐘)。回傳 (等了幾分→則數, 最長隊伍, 最老年齡, 丟掉幾則)。"""
    left, waits, longest, oldest, dropped = {}, {}, 0, 0, 0
    for now in range(len(next(iter(arrivals.values())))):
        for k, a in arrivals.items(): left[k, now] = a[now]
        if expire:
            for k, t in [x for x in left if x[0] in expire and now - x[1] > expire[x[0]]]:
                n = left.pop((k, t)); dropped += n if t in DAY else 0
        room = CAP
        while room > 1e-6 and left:
            key = pick(left, now); n = min(room, left[key]); room -= n; left[key] -= n
            if key[1] in DAY: waits[now - key[1]] = waits.get(now - key[1], 0) + n
            if left[key] <= 1e-6: del left[key]
        longest = max(longest, sum(left.values())); oldest = max([oldest] + [now - t for _, t in left])
    return waits, longest, oldest, dropped


def share(waits, limit): return sum(n for w, n in waits.items() if w <= limit) / sum(waits.values())


def median(waits):
    half, run = sum(waits.values()) / 2, 0
    for w in sorted(waits):
        run += waits[w]
        if run >= half: return w


FIFO = lambda left, now: min(left, key=lambda x: x[1])
LIFO = lambda left, now: max(left, key=lambda x: x[1])
RANK = {"已送達": 0, "配送中": 1, "已收件": 2}
IMPORTANT = lambda left, now: min(left, key=lambda x: (RANK[x[0]], x[1]))


def main():
    done, _ = split.stage(split.minutes(split.june())[:1440 * 4], lambda i: split.IMPORT * 2)
    each = {k: [d * split.PER_EVENT / 3 for d in done] for k in RANK}; rows = []
    for name, pick, expire in (("舊的先做", FIFO, None), ("新的先做", LIFO, None), ("「已送達」先做，其他照舊", IMPORTANT, None),
                               ("同上，「已收件」超過 30 分就不送", IMPORTANT, {"已收件": 30})):
        w, longest, old, drop = serve(each, pick, expire)
        rows.append((name, human(longest), old, median(w), f"{share(w, 10):.0%}", human(drop) if drop else "0"))
    total = sum(sum(a[t] for t in DAY) for a in each.values())
    print(f"[2027-06-18 當天 {human(total)} 則通知] 能力相同，只換順序")
    table(rows, ["順序", "隊伍最長", "最老一則 分", "中位數 分", "10 分內送出", "不送了"], right=(1, 2, 3, 4, 5))
    print("[長度一樣，等待不一樣] 隊伍裡都是 10,000 則")
    table([(n, f"{r:.0f}", f"{10_000 / r / 60:.0f}") for n, r in (("平常，一個工作者", split.SEND), ("供應商慢了十倍", split.SEND / 10), ("四個工作者", split.SEND * 4))],
          ["情況", "每秒做幾則", "排最後的要等 分"], right=(1, 2))


if __name__ == "__main__": main()
