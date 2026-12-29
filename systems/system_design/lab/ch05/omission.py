"""協調遺漏：壓測程式等前一個回來才送下一個，系統卡住時它也跟著停，最慘的那段沒有被量到。
一個連線、每 100 ms 該送一個、每個處理 20 ms；第 50 秒開始系統凍結 5 秒。"""
import sys

sys.path.insert(0, ".")
from sdlab.stats import mean, pct, table

EVERY, WORK, TOTAL, STOP, RESUME = .1, .02, 100, 50.0, 55.0


def finish(start):
    """start 開始處理的請求什麼時候做完；碰到凍結就等到恢復。"""
    return RESUME + WORK if STOP - WORK < start < RESUME else start + WORK


def scheduled():
    """使用者照自己的時間來，不管系統忙不忙。延遲從「該來的時候」算起。"""
    free, out = 0.0, []
    for i in range(int(TOTAL / EVERY)):
        t = i * EVERY; free = finish(max(t, free)); out.append(free - t)
    return out


def waits_for_reply():
    """常見的壓測寫法：送出、等回應、睡到下一個 100 ms、再送。延遲從「真的送出」算起。"""
    t, out = 0.0, []
    while t < TOTAL: done = finish(t); out.append(done - t); t = max(t + EVERY, done)
    return out


if __name__ == "__main__":
    rows = []
    for name, v in (("等回應才送下一個", waits_for_reply()), ("照時刻表送", scheduled())):
        rows.append((name, len(v), f"{mean(v) * 1000:,.0f}", *(f"{pct(v, q) * 1000:,.0f}" for q in (50, 95, 99)), f"{max(v) * 1000:,.0f}", sum(x > 1 for x in v)))
    print("[協調遺漏] 100 秒的測試，中間凍結 5 秒（毫秒）")
    table(rows, ["量法", "筆數", "平均", "p50", "p95", "p99", "最大", "超過 1 秒"], right=range(1, 8))
