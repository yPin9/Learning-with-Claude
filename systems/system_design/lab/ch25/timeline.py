"""逐家替換與一次切換：做到一半停下來，各留下什麼。人日是粗估，每週投入 6 人日是假設。"""
import sys
from datetime import date, timedelta

sys.path.insert(0, ".")
from ch25.order import SHARE
from sdlab.stats import table

START, PER_WEEK = date(2027, 2, 15), 6                                           # 農曆年後開工
SEAM = 12                                                                        # 接縫、比對工具、寫入端去重
WORK = [("企鵝冷鏈", 8), ("水獺店到店", 10), ("石虎快遞", 7), ("藍鯨貨運", 8), ("灰雁速遞", 6), ("山羌物流", 17)]
SHADOW = 2                                                                       # 每家影子兩週，和下一家的開發重疊
FREEZE = [(date(2027, 3, 25), date(2027, 4, 8)), (date(2027, 6, 4), date(2027, 6, 25))]   # 大象切換前後各一週；檔期前兩週到後一週


def plan():
    used, out = SEAM, []
    for c, d in WORK:
        used += d; t = START + timedelta(weeks=used / PER_WEEK + SHADOW)
        for a, b in FREEZE:
            if a <= t <= b: t = b + timedelta(days=4)
        if out: t = max(t, out[-1][3] + timedelta(days=7))                       # 兩次切換至少隔一週，出事才知道是誰
        out.append((c, d, used, t))
    return out


def main():
    P, done, rows = plan(), 0, []
    for c, d, used, t in P: done += SHARE[c]; rows.append((c, d, used, t.isoformat(), f"{done:.0%}"))
    table(rows, ["物流商", "人日", "累計", "切換日", "走新路的包裹"], right=(1, 2, 4))
    total = P[-1][2]; print(f"[中途停下來] 全部 {total} 人日；最後一家切換 {P[-1][3]}")
    rows = []
    for day in (date(2027, 4, 1), date(2027, 5, 1), date(2027, 6, 18)):
        n = [c for c, _, _, t in P if t <= day]; rows.append((day.isoformat(), len(n), f"{sum(SHARE[c] for c in n):.0%}", "0%"))
    table(rows, ["停在", "已換幾家", "逐家：走新路", "一次切換：走新路"], right=(1, 2, 3))


if __name__ == "__main__": main()
