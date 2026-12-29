"""用法：uv run python ch25/roi.py [ladder|monte|tornado|ask ...]"""
import sys
import numpy as np
from model import *

wan = lambda v: f"{v / 1e4:,.1f} 萬"


def ladder():
    print(f"[同一個組合，五種 ROI] {'＋'.join(BUNDLE)}，開發 {ENG:.0f} 人日，相關客服單每月 {TICKETS:.0f} 張")
    print(f"  A/B 測試：失敗的嘗試少掉 {MID:.0%}（用區間下緣是 {LOW:.0%}）")
    all_t, year = TICKETS * TICKET * 12, LOST * 12
    cost = (ENG * MIDS["overrun"] + MIDS["other"]) * DAY
    ramp = FEE * months_paid(12) / 12                     # 一年內陸續留住一家，第一年平均只收到約半年的月費
    rows = [("只算開發人日；流失全部算 UX 的；留住就收滿一年", ENG * DAY, all_t + year * MID * FEE * 12),
            ("補上設計、測試與超時", cost, all_t + year * MID * FEE * 12),
            ("陸續留住、只算毛利、改用 A/B 的下緣", cost, all_t + year * LOW * ramp * MIDS["margin"]),
            ("流失裡只有一成和訂房難用有關（猜的）", cost, all_t + year * 0.1 * LOW * ramp * MIDS["margin"]),
            ("流失改善＝0，客服單少 45%", cost, all_t * MIDS["tickets"])]
    for i, (name, c, v) in enumerate(rows, 1):
        print(f"  {i}. {name}｜花 {wan(c)}｜拿回 {wan(v)}｜ROI {(v - c) / c:+.0%}")


def monte():
    x = draw()
    print("[蒙地卡羅] 十萬次，每個參數在自己的範圍內均勻抽")
    print("  看幾個月｜淨額 第 5～95 百分位（中位數）｜回本的比例｜流失改善＝0 時回本的比例")
    for h in (12, 24, 36):
        c, t, ch = net(x, h)
        n = c * -1 + t + ch
        lo, mid, hi = np.percentile(n, [5, 50, 95])
        print(f"  {h}｜{wan(lo)}～{wan(hi)}（{wan(mid)}）｜{(n > 0).mean():.0%}｜{(t > c).mean():.0%}")


def tornado(h=24):
    base = net(MIDS, h); b = base[1] + base[2] - base[0]
    print(f"[哪個參數最要緊] 看 {h} 個月；其他放中間值，一次只動一個；中間值的淨額 {wan(b)}")
    rows = []
    for k, (a, z, why) in P.items():
        v = [(lambda r: r[1] + r[2] - r[0])(net({**MIDS, k: e}, h)) for e in (a, z)]
        rows.append((abs(v[1] - v[0]), why, a, z, min(v), max(v)))
    for w, why, a, z, lo, hi in sorted(rows, reverse=True):
        print(f"  {why}｜{a:.2g}～{z:.2g}｜{wan(lo)}～{wan(hi)}｜擺動 {wan(w)}")


def ask():
    cost, t, _ = net(MIDS)
    m = 12 - MIDS["delay"]
    each = FEE * months_paid(m) / m * MIDS["margin"]      # 上線後陸續留住一家，第一年平均多收的毛利
    need = (cost - t) / each
    print(f"[打平] 花 {wan(cost)}，省客服 {wan(t)}；還差的部分要在上線後留住 {need:.1f} 家")
    print(f"  上線後到年底原本會流失 {LOST * m:.0f} 家，等於要留住其中 {need / (LOST * m):.0%}")
    best = min(((float(r["effort_days"]) * DAY / (sum(u in r["ux_ids"].split() for u in UX) / 3 * TICKET), k)
                for k, r in B.items() if any(u in r["ux_ids"].split() for u in UX)))
    print(f"[只靠省客服] 就算客服單全部消失、只算開發人日，最快回本的 {best[1]} 也要 {best[0]:.0f} 個月")
    print("[先弄清楚流失占比值多少] 看幾個月｜占比要超過多少才回本｜現在就決定｜先知道占比再決定")
    x = draw(); s = x["share"]
    for h in (12, 24, 36):
        c, tt, _ = net(x, h)
        slope = net({**x, "share": 1.0}, h)[2].mean()     # 期望淨額對「流失占比」是一條直線
        given = tt.mean() - c.mean() + slope * s
        print(f"  {h}｜{(c.mean() - tt.mean()) / slope:.0%}｜{wan(max(given.mean(), 0))}｜{wan(np.maximum(given, 0).mean())}")
    d = float(B["BL-08"]["effort_days"])
    c8 = (d * MIDS["overrun"] + 4) * DAY                  # 4 人日是找輔助技術使用者實測的假設
    y = FEE * 12 * MIDS["margin"]
    print(f"[另一種錢：標案] BL-08 花 {wan(c8)}；一家平均大小的客戶一年毛利 {wan(y)}")
    print(f"  只看一年，得標機率要多 {c8 / y:.0%}；合約三年，多 {c8 / y / 3:.0%} 就打平")
    att, users = 2386, 759                                # Ch 2 的四週漏斗
    print(f"[客戶那一邊] 若 32,000 人的頻率和事件裡的 {users} 人一樣，下緣 {LOW_PP:.1%} ＝ 每四週多訂到 {32000 * att / users * LOW_PP:,.0f} 筆")


for f in sys.argv[1:] or ["ladder", "monte", "tornado", "ask"]:
    {"ladder": ladder, "monte": monte, "tornado": tornado, "ask": ask}[f]()
