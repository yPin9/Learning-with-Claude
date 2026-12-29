"""把訪談裡的好處換成每店每月的錢，和現價比。時薪、換成別的用途的比例都是假設，所以給範圍。
用法：python ch08/value.py [--zero]    --zero：時間不值錢（省下的時間沒有少付任何一筆錢）"""
import sys
from pathlib import Path
LAB = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(LAB), str(LAB / "ch07")]
from pslib.cohorts import survival
from pslib.fmt import pct, table
from stores import live

# 低、中、高。時薪低＝2027 年每小時最低工資 205 元；比例＝省下的時間裡真的拿去做別的事的比例
WAGE, REUSE = (205, 250, 350), (.5, .75, 1.0)
CLAIMS = {  # 區隔: (每店每月省幾小時 低／中／高, 出處)
    "單店": ([m * 52 / 12 / 60 for m in (40, 50, 70)], "V02-A1 每週一個多小時→二十分鐘"),
    "連鎖": ([m * 52 / 12 / 60 for m in (40, 50, 70)], "借用 V02 的單店，沒有連鎖的量測"),
    "診所": ([1.5, 2.0, 2.5], "V06-A1 兩個院區共省半天，除以 2"),
}


def monthly(seg, i, zero=False):
    return CLAIMS[seg][0][i] * WAGE[i] * (0 if zero else REUSE[i])


def price():
    c = live(); return {s: g.mrr.sum() / g.now.sum() for s, g in c.groupby("segment")}


if __name__ == "__main__":
    zero = "--zero" in sys.argv; p = price()
    print("[時間不值錢] " if zero else "[只算省下的時間] ", "每店每月，元", sep="")
    rows = []
    for s in CLAIMS:
        lo, mid, hi = [monthly(s, i, zero) for i in range(3)]
        rows.append([s, f"{lo:,.0f}", f"{mid:,.0f}", f"{hi:,.0f}", f"{p[s]:,.0f}", pct(mid / p[s], 0)])
    table(rows, ["", "低", "中", "高", "現在付", "中÷現價"])
    if zero:
        print("  剩下的價值：沒有任何一筆有金額的證據"); sys.exit()
    for s, (h, src) in CLAIMS.items(): print(f"  {s}：每月 {h[0]:.1f}～{h[2]:.1f} 小時（{src}）")
    h = 40 * 52 / 12 / 60
    print(f"[和 Ch 4 對帳] {h:.1f} 小時 × 250 元＝{h * 250:.0f} 元，那是客戶得到的；乘上願意分出來的 30% 才是 {h * 250 * .3:.0f} 元")
    print("[現價是價值的三成或五成的話，客戶心裡至少要值多少]")
    table([[s, f"{p[s] / .3:,.0f}", f"{p[s] / .5:,.0f}", f"{monthly(s, 2):,.0f}"] for s in CLAIMS], ["", "三成", "五成", "時間的高估計"])
    import pslib.data as d
    c = d.customers()
    print("[時間價值能不能解釋誰留下來]")
    table([[s, pct(monthly(s, 1) / p[s], 0), pct(survival(c[c.segment == s], 12)[12], 0)] for s in CLAIMS], ["", "時間價值÷現價", "滿 12 月還在"])
