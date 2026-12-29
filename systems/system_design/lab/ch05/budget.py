"""大象的 300 ms 怎麼分。網路時間是假設；應用程式、資料庫、等連線取自 latency.csv 的平日與尖峰，各段獨立抽樣。
API 一次跑兩條查詢，查詢頁跑三條，所以資料庫那一段乘 2/3（簡化）。"""
import random
import sys

sys.path.insert(0, ".")
from ch05.tail import load, ms, over
from sdlab import case
from sdlab.stats import pct, table

LIMIT, NET_MS, NET_SIGMA, INDEX = 300, 40, .4, .4        # 索引剩四成是文彬的猜測，見 Ch 1


def calls(period, index, rng, n=50_000, wait=1.0):
    db = [x * 2 / 3 * (INDEX if index else 1) for x in load(period, "db_ms")]
    pick = lambda v: rng.choices(v, k=n)
    net = [rng.lognormvariate(0, NET_SIGMA) * NET_MS for _ in range(n)]
    seg = [net, pick(load(period, "app_ms")), pick(db), [x * wait for x in pick(load(period, "queue_ms"))]]
    return seg, [sum(x) for x in zip(*seg)]


if __name__ == "__main__":
    rng = random.Random(case.SEED); rows = []; kept = None
    for name, period, index, wait in (("平日，現況", "weekday", 0, 1), ("平日，加索引", "weekday", 1, 1), ("平日，加索引、等連線減半", "weekday", 1, .5),
                                      ("檔期尖峰，現況", "peak", 0, 1)):
        seg, total = calls(period, index, rng, wait=wait); kept = kept or total
        rows.append((name, *(ms(pct(s, 95)) for s in seg), ms(pct(total, 95)), f"{1 - over(total, LIMIT):.1%}"))
    print(f"[預算 {LIMIT} ms] 每段的 p95、整次的 p95（毫秒）、在預算內的比例")
    table(rows, ["情況", "網路", "應用程式", "資料庫", "等連線", "整次", "預算內"], right=range(1, 7))
    slow = over(kept, LIMIT)
    print(f"[訂單列表頁] 平日每次呼叫有 {slow:.1%} 超過 {LIMIT} ms；一頁逐筆呼叫的話，至少一格來不及的比例：" +
          "，".join(f"{n} 筆 {1 - (1 - slow) ** n:.0%}" for n in (1, 5, 10, 20)))
