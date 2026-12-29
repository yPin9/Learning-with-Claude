"""幾種備援方式，放進同一組故障裡比。發生率與修復時間全部是假設，沒有統計依據；只拿來比選項，請換成自己的。
簡化：只算「查不到」，不算變慢；同一時間只壞一種；修復時間是對數常態。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

RATE = {"主機": .25, "可用區": .10, "變更": 1.0, "錯資料": .10, "區域": .02}          # 一年幾次；變更那一格是 2026 年真的發生過的一次（INC-08）
RESTORE = 180                                            # 沒有可用的副本：從備份還原 133 分（Ch 7）＋發現、決定、檢查 47 分
FIX = {"主機": RESTORE, "可用區": 240, "變更": 35, "錯資料": RESTORE, "區域": 360}     # 中位數，分鐘
OPTIONS = [   # 名稱, 換掉的修復分鐘, 每月多付, 第一年人日
    ("甲 現況：同區副本，沒演練過", {}, 0, 0),
    ("乙 同區副本，每季演練切換", {"主機": 25}, 0, 13),
    ("丙 副本搬到另一區，每季演練", {"主機": 25, "可用區": 25}, None, 18),
    ("丁 另一區專用待命，自動切換", {"主機": 2, "可用區": 2}, None, 24),
    ("戊 兩個區域各一套", {"主機": 2, "可用區": 2, "區域": 30}, None, 90),
    ("丙＋改結構不停機（Ch 24）", {"主機": 25, "可用區": 25, "變更": 5}, None, "18＋Ch 24")]
YEARS, BUDGET = 20_000, 43.2


def monthly():
    """丙、丁、戊每月多付多少。跨區流量＝每筆事件連索引 1,700 bytes，寫入日誌抓兩倍。"""
    P = costs.price; copy = case.PARCELS_PER_MONTH * case.EVENTS_PER_PARCEL * (case.ROW_BYTES + case.INDEX_BYTES) * 2 / 1e9 * P("cross_zone")
    store = case.db_gb() * P("db.storage") / 3           # 單價含主庫、副本與備份；再多一份抓三分之一（假設）
    spare = P("db.16vcpu") + store
    return {"丙": copy, "丁": copy + spare, "戊": copy + spare + P("db.16vcpu") + case.APP_SERVERS * P("app.server") + case.parcels_kept() * case.PHOTO_KB / 1e6 * P("object.standard")}


def run(fix, works=1.0, rate=RATE, seed=case.SEED, years=YEARS):
    """works：切換成功的機率；失敗就退回沒有備援時的修復時間。回傳 ({原因: 一年平均分鐘}, 一年內至少一個月超過額度的比例)。"""
    rng = random.Random(seed); total = dict.fromkeys(rate, 0.0); over = 0
    for _ in range(years):
        month = [0.0] * 12
        for what, r in rate.items():
            t = rng.expovariate(r)
            while t < 1:
                mid = fix[what] if what in fix and rng.random() < works else FIX[what]
                m = mid * rng.lognormvariate(0, .5); total[what] += m; month[int(t * 12)] += m; t += rng.expovariate(r)
        over += max(month) > BUDGET
    return {k: v / years for k, v in total.items()}, over / years


def main():
    cost = monthly(); rows = []
    for name, fix, _, days in OPTIONS:
        t, over = run(fix); rows.append((name, *(f"{t[k]:.0f}" for k in RATE), f"{sum(t.values()):.0f}", f"{over:.0%}", f"{cost.get(name[0], 0):,.0f}", days))
    print(f"[備援的選項] 模擬 {YEARS:,} 年；一年平均停幾分鐘，照原因分")
    table(rows, ["選項", *RATE, "合計", "有一個月超過 43 分", "每月多付", "第一年人日"], right=range(1, 10))
    c, d = (sum(run(OPTIONS[i][1])[0].values()) for i in (2, 3)); more = (cost["丁"] - cost["丙"]) * 12
    print(f"  從丙到丁：一年多付 {more / 1e4:,.0f} 萬，平均少停 {c - d:.0f} 分鐘，每分鐘 {more / (c - d) / 1e4:.0f} 萬")
    print("[切換真的會成功嗎] 丙、丁把主機與可用區那兩格加起來，一年平均停幾分鐘")
    rows = []
    for w in (1, .9, .5, 0):
        c = [sum(run(OPTIONS[i][1], w)[0][k] for k in ("主機", "可用區")) for i in (2, 3)]; rows.append((f"{w:.0%}", *(f"{x:.0f}" for x in c)))
    table(rows, ["切換成功的機率", "丙", "丁"], right=(0, 1, 2))
    a = .995; both = 1 - (1 - a) ** 2; print(f"[紙上的算法] 一台 {a:.1%}，兩台都壞的機率相乘：{both:.4%}，一年停 {(1 - both) * 525_600:.0f} 分鐘")
    print("[猜錯發生率會不會換排名] 可用區故障改成一年 0.3 次（三倍）")
    r3 = {**RATE, "可用區": .3}; table([(OPTIONS[i][0], f"{sum((x := run(OPTIONS[i][1], rate=r3))[0].values()):.0f}", f"{x[1]:.0%}") for i in range(4)], ["選項", "合計", "有一個月超過 43 分"], right=(1, 2))


if __name__ == "__main__": main()
