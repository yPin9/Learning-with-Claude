"""評審抽樣：看得完幾頁、該看哪幾頁。所有頁數、比例與分鐘數都是假設，請換成自己的。
用法：uv run python ch37/sampling.py"""
from math import comb

PAGES, MIN_EACH, HOURS = 60, 30, 6   # 一個月產出的畫面數、每頁認真看要幾分鐘、小安每月排得出的時數
cap = HOURS * 60 // MIN_EACH
print(f"[看得完嗎] 一個月 {PAGES} 頁，全看要 {PAGES * MIN_EACH / 60:g} 小時；排得出 {HOURS} 小時，看得完 {cap} 頁")

HIGH, BAD_HIGH, BAD_LOW = 10, 4, 2   # 高風險頁 10 頁中 4 頁有嚴重問題；其餘 50 頁中 2 頁
SEE = 0.7                            # 看了也不一定看得出來：假設認真看的人抓得到七成
bad = BAD_HIGH + BAD_LOW
found = lambda k_high, k_low: SEE * (k_high * BAD_HIGH / HIGH + k_low * BAD_LOW / (PAGES - HIGH))
none = lambda n, b, k: comb(n - b, k) / comb(n, k)
print(f"[怎麼分配這 {cap} 頁] 假設共有 {bad} 頁有嚴重問題")
print(f"  隨機抽 {cap} 頁　　　　　　　　 平均抓到 {SEE * bad * cap / PAGES:.1f} 頁；抽到的全部沒問題的機率 {none(PAGES, bad, cap):.0%}")
print(f"  高風險 {HIGH} 頁全看＋隨機 {cap - HIGH} 頁　平均抓到 {found(HIGH, cap - HIGH):.1f} 頁")
print("[抽了都沒問題，能說多少] 真實比例的 95% 單側上限")
print("  " + "、".join(f"抽 {n} 頁 0 個：{1 - 0.05 ** (1 / n):.0%}" for n in (5, 12, 30, 59)))
