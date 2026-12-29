"""INC-25 之後要停多久？「預算」這個比喻有兩種讀法。再看單一事故各用掉多少。"""
from statistics import median

from ch02.text import pad
from ch05.window import hours
from srelab import slo, traffic as T
from srelab.data import rows

LIMIT = 0.20                                          # 單一事故用掉 20% 就要檢討（Google 範例政策）


if __name__ == "__main__":
    total, bad = map(sum, T.load("checkout"))
    usual = median(int(r["total"]) for r in rows("months") if r["journey"] == "checkout")
    print(f"[把超支當成債] 二月失敗 {bad:,} 次，下單目標 99.5%，不拆開賣")
    for name, n in (("照二月的量", total), ("照平常一個月的量", usual)):
        w = bad / slo.budget(n, 0.995)
        print("  " + pad(name, 18) + f"每 28 天的預算 {slo.budget(n, 0.995):5,.0f} 次 → 要 {w:5.1f} 個 28 天，約 {w * 28 / 365:.1f} 年一次都不失敗")
    first, n, b = hours()
    s, t, x = first[-1]
    print(f"[拆開之後] 平日用掉 {slo.used(n, b, 0.995):.0%}；{s[5:10]} 那一小時容許 {slo.budget(t, 0.99):,.0f} 次，失敗 {x:,} 次")
    print(f"[單一事故用掉多少 28 天的預算] 超過 {LIMIT:.0%} 就要檢討")
    allow = {"browse": slo.budget(sum(T.load('browse')[0]), 0.999), "checkout": slo.budget(n, 0.995)}
    for j, a, z, _, inc in T.FAULTS:
        if (j, inc) == ("checkout", "INC-25"):
            continue                                  # 已經由開賣那條處理
        x = sum(T.load(j)[1][T.minute(a):T.minute(z)])
        print("  " + pad(f"{inc} {T.NAMES[j]}", 20) + f"失敗 {x:6,} 次　{x / allow[j]:6.1%}　{'要檢討' if x / allow[j] > LIMIT else '不用（照這條規則）'}")
