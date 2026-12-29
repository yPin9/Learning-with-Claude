"""標籤怎麼變成時間序列：真的建立序列，量程式自己的記憶體與 /metrics 頁面大小。"""
import itertools
import math
import tracemalloc

from ch02.text import pad
from srelab.metrics import Registry

RESULT = ("ok", "sold_out", "payment_failed", "error")          # 送出訂單的結果
PAY = ("card", "atm", "store", "wallet")                        # 付款方式
VENUE = tuple(f"v{i:02}" for i in range(23))                    # 場館
ORDERS_A_DAY = round(3_100_000 / 2.4 / 365)                     # 一年 310 萬張票，一筆 2.4 張

WIDTHS = (34, 12, 12, 14)


def build(label_sets):
    """每一組標籤記一次等待時間。回傳 (序列數, 程式記憶體 MB, 頁面 MB)。"""
    tracemalloc.start()
    r = Registry()
    h = r.histogram("order_seconds", "送出到答覆")
    for labels in label_sets:
        h.observe(0.4, **labels)
    mem = tracemalloc.get_traced_memory()[0]
    tracemalloc.stop()
    return r.series(), mem / 2**20, len(r.expose()) / 2**20


def product(**values):
    return [dict(zip(values, combo)) for combo in itertools.product(*values.values())]


def row(*cells):
    print("  " + "".join(pad(str(c), w, i > 0) for i, (c, w) in enumerate(zip(cells, WIDTHS))))


def main():
    row("等待時間的標籤", "標籤組合", "時間序列", "指標頁面")
    cases = [("結果", product(result=RESULT)), ("結果、付款方式", product(result=RESULT, pay=PAY)),
             ("結果、付款方式、場館", product(result=RESULT, pay=PAY, venue=VENUE))]
    cases += [(f"訂單編號，跑了 {t}", [{"order": f"K{i:09}"} for i in range(n)])
              for t, n in (("1 小時", math.ceil(ORDERS_A_DAY / 24)), ("1 天", ORDERS_A_DAY), ("7 天", ORDERS_A_DAY * 7))]
    for title, sets in cases:
        n, mem, page = build(sets)
        row(title, f"{len(sets):,}", f"{n:,}", f"{page:.1f} MB" if page >= 0.1 else f"{page * 1024:.0f} KB")
    print(f"  最後一列，訂單服務自己多用了約 {round(mem, -1):.0f} MB 記憶體")


if __name__ == "__main__":
    main()
