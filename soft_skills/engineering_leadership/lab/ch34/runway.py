"""同一家公司，幾個月？三月三十一日那天，缺口又是多少？"""
from money34 import ARR, BURN, CASH, COST, TARGET, W, gap, ENG, OTHER

if __name__ == "__main__":
    print(f"[12/31] 現金 {CASH/W:,.0f} 萬，每月淨流出 {BURN/W:,.0f} 萬 → {CASH/BURN:.1f} 個月；要 {TARGET} 個月，一年得改善 {gap(CASH)/W:,.0f} 萬")
    print("[什麼都不做，只是時間過去]")
    for n, d in ((0, "2026-12-31"), (1, "2027-01-31"), (2, "2027-02-28"), (3, "2027-03-31"), (6, "2027-06-30")):
        c = CASH - n * BURN
        print(f"  {d}  現金 {c/W:,.0f} 萬｜{c/BURN:4.1f} 個月｜缺口 {gap(c)/W:,.0f} 萬")
    late = BURN / TARGET * 12
    print(f"  每晚一個月，缺口多 {late/W:,.0f} 萬")
    two = (ENG + OTHER) / 14 * 2
    normal = BURN - two / 12
    c = CASH - two - 3 * normal
    print(f"[換一種帳] 全公司兩個月的獎金共 {two/W:,.0f} 萬。如果 4,800 萬還沒扣掉它，而它在二月發：")
    print(f"  3/31 現金 {c/W:,.0f} 萬；用平均流出算 {c/BURN:.1f} 個月，用三月當月的流出算 {c/normal:.1f} 個月")
    print("[另外兩種看起來有改善的做法]")
    a = ARR / 12
    print(f"  每家客戶早一個月付款：現金一次多 {a/W:,.0f} 萬 → {(CASH+a)/BURN:.1f} 個月，之後每月流出沒有變")
    print(f"  同樣 {a/W:,.0f} 萬用在每年省下來：{CASH/((COST-a-ARR)/12):.1f} 個月")
