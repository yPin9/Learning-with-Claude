"""參考解答用到的三張表：加上混搭之後的成本、一次改一個、全部一起晃。先做完自己的再跑。"""
import sys

sys.path[:0] = [".", "practice-d"]
import tco
from sdlab.stats import table

MIX = dict(option="只把簡訊交給乙", short="乙簡訊", setup_days=20, monthly_fixed=15000, ntd_per_1000=6, sends="簡訊", ops_days_per_month=2, exit_days=8, tickets_left=.5, data_region="台灣")
CASES = (("照原本的假設", {}), ("甲漲價三成", {"甲價": 1.3}), ("大象加入", {"大象": 1}), ("客服單兩倍", {"客服單": 240}), ("客服單 360 張", {"客服單": 360}), ("大象加入，客服單也漲到 360", {"大象": 1, "客服單": 360}), ("維運都估少了一半", {"維運": 2}), ("看五年", {"月數": 60}))


def main():
    opts = [*tco.load(), MIX]; names = [o["short"] for o in opts]
    print("[加上混搭] 萬元"); tco.show(opts)
    rows = []
    for n, kw in CASES:
        w = tco.world(**kw); a, b = tco.ranking(opts, w)[:2]; rows.append((n, *(f"{tco.total(o, w):.0f}" for o in opts), a[1], f"{b[0] - a[0]:.0f}"))
    print("[一次改一個] 三年總成本 萬元"); table(rows, ["改了什麼", *names, "最便宜", "贏"], right=[*range(1, 7), 8])
    print("[全部一起晃] 0.5～2 倍，4,000 次"); table([(k, f"{p:.0%}", f"{r:.0f}") for k, (p, r) in tco.shake(opts).items()], ["選項", "最便宜的比例", "平均多付 萬"], right=(1, 2))
    v, who = tco.turning(opts, "先不動", "客服單", range(120, 2000, 5)); e = next(v for v in range(120, 2000, 5) if tco.ranking(opts, tco.world(大象=1, 客服單=v))[0][1] != "先不動")
    print(f"[翻盤點] 每月「沒收到通知」的客服單到 {v} 張，換成{who}；大象加入時，原本的客戶要到 {e} 張")

    o = {x["short"]: x for x in opts}; T, now = tco.total, o["先不動"]
    fee = lambda x: T(o["乙簡訊"]) - T({**o["乙"], "ntd_per_1000": x}); price = next(x / 100 for x in range(600, 0, -1) if fee(x / 100) >= 0)
    many = next(v for v in range(120, 9000, 10) if T(o["甲"], tco.world(客服單=v)) < T(now, tco.world(客服單=v)))
    per = o["乙簡訊"]["ntd_per_1000"] / 1000 * 36 / 1e4; sms = tco.monthly_notices("簡訊", 0) + (T(o["丙"]) - T(o["乙簡訊"])) / per
    print(f"[輪到別人的地方] 甲：每月 {many:,} 張才便宜過先不動；乙全包：每千則要談到 {price:.2f} 元以下才便宜過只送簡訊；丙：每月簡訊超過 {sms / 1e4:,.0f} 萬則才便宜過乙簡訊")


if __name__ == "__main__": main()
