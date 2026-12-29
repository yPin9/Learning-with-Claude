"""快取放哪裡：共用一份，還是每個工作程序各一份（請求隨機分派）。"""
import random
import sys

sys.path.insert(0, ".")
from ch11 import traffic
from sdlab import cachesim, case
from sdlab.stats import table

W = case.APP_SERVERS * case.WORKERS_PER_SERVER


def split(trace, n, ttl, seed=1):
    rng = random.Random(seed); return cachesim.simulate([(t, (k, rng.randrange(n))) for t, k in trace], None, ttl=ttl).hit_ratio


rows = []
for title, tr in (("收件人看包裹", traffic.pages()), ("店家名稱與設定（平日）", traffic.shops(case.per_second(5)[0], 6 * 3_600)), ("店家名稱與設定（檔期尖峰）", traffic.shops(case.per_second(5)[1], 1_800))):
    for ttl in (60, 600): rows.append((title, f"{ttl} 秒", *(f"{split(tr, n, ttl):.0%}" for n in (1, case.APP_SERVERS, W))))
table(rows, ["流量", "TTL", "共用一份", f"每台主機一份（{case.APP_SERVERS}）", f"每個程序一份（{W}）"], right=range(1, 5))
