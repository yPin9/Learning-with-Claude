"""備援請求：第一個太久沒回來，就向另一台再問一次，先回來的算數。
簡化：兩台的慢互相獨立；沒有模擬多出來的請求造成的排隊；輸的那一個沒有取消，算完整的一次。"""
import random
import sys

sys.path.insert(0, ".")
from ch05.tail import load, ms, over
from sdlab import case
from sdlab.stats import pct, table


def hedge(first, second, wait):
    """wait 毫秒後還沒回來就送第二個。回傳 (每次的延遲, 多送的比例)。"""
    sent = sum(a > wait for a in first)
    return [a if a <= wait else min(a, wait + b) for a, b in zip(first, second)], sent / len(first)


if __name__ == "__main__":
    n = 200_000; rng = random.Random(case.SEED); v = load("weekday", "db_ms")
    a, b = rng.choices(v, k=n), rng.choices(v, k=n); rows = []
    for name, wait in (("不送", None), ("立刻送兩個", 0), ("等到 p95 再送", pct(v, 95)), ("等到 p99 再送", pct(v, 99))):
        got, extra = (a, 0) if wait is None else hedge(a, b, wait)
        rows.append((name, "－" if wait is None else ms(wait), *(ms(pct(got, q)) for q in (50, 95, 99, 99.9)), f"{extra:.0%}"))
    print("[平日] 只看資料庫那一段；兩台副本的慢互不相關（毫秒）")
    table(rows, ["做法", "等多久", "p50", "p95", "p99", "p99.9", "多送"], right=range(1, 7))
    wait = pct(v, 95); same, extra = hedge(a, a, wait)
    print(f"[慢是查詢本身造成的] 換一台也一樣慢：p99 從 {ms(pct(a, 99))} 變成 {ms(pct(same, 99))}，還是多送 {extra:.0%}")
    day, peak = load("weekday"), load("peak"); wait = pct(day, 95)
    print(f"[檔期尖峰] 用平日的 p95（{ms(wait)} ms）當門檻：平日多送 {over(day, wait):.0%}，尖峰多送 {over(peak, wait):.0%}")
