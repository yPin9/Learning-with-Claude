"""水獺掛住 40 分鐘，其他五家會怎樣？比較四種分工作者的方法。
平日下午，每 15 分鐘開一班，把新到的事件切成一頁 100 筆，一頁是一件工作。
簡化：六家的事件平均到達（真實的檔案型物流商集中在晚上）；取得時間用中位數；寫庫與通知每筆 9.5 毫秒；
掛住的那 40 分鐘，水獺的每一次呼叫都等到最後一刻才失敗，那一頁留到下一班再拿。"""
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

SICK, PAGE, TICK = "水獺店到店", 100, 900
PER_SEC = case.PARCELS_PER_MONTH / case.DAYS * case.EVENTS_PER_PARCEL * case.HOURLY[14] / 3600       # 14 點那一小時


def pages(share): return max(1, round(PER_SEC * share * TICK / PAGE))


# {物流商: (占比, 每頁取得要幾秒)}；檔案型一班只取一個檔，時間攤給每一頁
C = {r["carrier"]: (s := float(r["share"]), float(r["median_ms"]) / 1000 / (pages(s) if r["pull"] == "檔案" else 1)) for r in costs.read("carriers.csv")}
HANGS = [(7200 + m * 60, 7200 + m * 60 + 2400) for m in range(0, 15, 3)]     # 掛住 40 分鐘；從班次的第 0、3、6、9、12 分鐘開始各試一次
END = 5 * 3600


def run(workers, cap=None, limit=None, hang=HANGS[0]):
    """workers 個工作者共用一條隊伍；cap＝同一家最多占幾個；limit＝一次呼叫最多等幾秒。
    回傳 {物流商: 最舊的一筆晚了幾分鐘}, 掛住期間工作者被水獺占住的比例。"""
    free = [0.0] * workers; queue, busy, late, held = [], [], dict.fromkeys(C, 0.0), 0.0
    left = {c: [] for c in C}                      # 等下一班的頁：每頁記最早到達的時間
    t, next_tick = 0.0, 0
    while t < END:
        if t >= next_tick:
            for c, (share, _) in C.items():
                n = pages(share); fresh = [next_tick - TICK + TICK * i / n for i in range(n)] if next_tick else []
                queue += [(c, a) for a in left[c] + fresh]; left[c] = []
            next_tick += TICK
        for w in range(workers):
            if free[w] > t: continue
            for i, (c, a) in enumerate(queue):
                if cap and sum(b[0] == c and b[1] > t for b in busy) >= cap: continue
                queue.pop(i); sick = c == SICK and hang[0] <= t < hang[1]
                if sick:
                    end = min(hang[1], t + limit) if limit else hang[1]; held += end - t; left[c].append(a)
                else:
                    end = t + C[c][1] + PAGE / case.importer_rate(); late[c] = max(late[c], (end - a) / 60)
                free[w] = end; busy = [b for b in busy if b[1] > t] + [(c, end)]; break
        t = min([x for x in free if x > t] + [next_tick])
    return late, held / (workers * (hang[1] - hang[0]))


WAYS = [("現在：1 個程序，輪流", dict(workers=1)), ("加到 6 個，誰有空誰拿", dict(workers=6)), ("加到 12 個，誰有空誰拿", dict(workers=12)),
        ("1 個程序，每次最多等 10 秒", dict(workers=1, limit=10)), ("6 個，一家最多占 1 個", dict(workers=6, cap=1)), ("6 個，一家最多 2 個，等 10 秒", dict(workers=6, cap=2, limit=10))]


def main():
    print(f"平日 14 點，每秒 {PER_SEC:.0f} 筆事件；水獺占 {C[SICK][0]:.0%}，每一班約 {PER_SEC * C[SICK][0] * TICK / PAGE:.0f} 頁；掛住 40 分鐘，試五種開始時間，取最糟的")
    rows = []
    for name, kw in WAYS:
        ok, _ = run(hang=(END * 9, END * 9 + 1), **kw); runs = [run(hang=h, **kw) for h in HANGS]; others = lambda d: max(v for c, v in d.items() if c != SICK)
        rows.append((name, f"{others(ok):.0f}", *(f"{max(xs):.0f}" for xs in ([others(d) for d, _ in runs], [d[SICK] for d, _ in runs])), f"{max(h for _, h in runs):.0%}"))
    table(rows, ["怎麼分工作者", "平常最晚 分", "其他五家最晚 分", "水獺最晚 分", "工作者被占住"], right=(1, 2, 3, 4))


if __name__ == "__main__": main()
