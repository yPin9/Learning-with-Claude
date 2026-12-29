"""「有串 POS 的客戶流失低很多」：原本的比法、換成一個沒有意義的事件、改成地標分析、再看它有多大把握。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import cohorts, data
from pslib.fmt import pct, table

c = data.customers(); at = {m: k for k, m in enumerate(data.MONTHS)}; c["wait"] = [at[m] - s if m else np.nan for m, s in zip(c.pos_connected_month, c.start_i)]; r = np.random.default_rng(26)
if not c.wait.notna().any(): sys.exit("沒有任何一家串過 POS，不能比")
k = c.wait.notna()
print("[原本的比法] 到 2026-12 為止"); table([[n, len(g), pct(g.churned.mean(), 0), f"{g.age.median():.0f} 個月"] for n, g in (("有串 POS", c[k]), ("沒有串", c[~k]))], ["", "家數", "已經離開", "觀察到多久（中位數）"])
w = c.wait[k]; print(f"[串之前先待了多久] 中位數 {w.median():.0f} 個月，四分之一的人等了 {w.quantile(.75):.0f} 個月以上；第一個月就走的客戶裡，有串的 {int((k & c.churned & (c.age == 1)).sum())} 家／{int((c.churned & (c.age == 1)).sum())} 家")


def fake(rate=.035):
    """每家客戶每個月有 rate 的機會「換大頭貼」，和去留完全無關。回傳照原本比法算出來的差距。"""
    did = r.geometric(rate, len(c)) < c.age.to_numpy() + (~c.churned).to_numpy(); return c.churned[~did].mean() - c.churned[did].mean(), did.mean()


z = np.array([fake() for _ in range(500)]); print(f"[換過大頭貼的客戶] 用亂數決定誰在哪個月換，跑 500 次：平均 {pct(z[:, 1].mean(), 0)} 的客戶換過，流失比沒換的低 {z[:, 0].mean() * 100:.0f} 點（95% 的時候在 {np.percentile(z[:, 0], 2.5) * 100:.0f} 到 {np.percentile(z[:, 0], 97.5) * 100:.0f} 之間）；POS 那張表的差距是 {(c.churned[~k].mean() - c.churned[k].mean()) * 100:.0f} 點")


def gone(age, dead, L, ahead):
    """站在第 L 個月之後，ahead 個月內走掉的比例（存活曲線，處理還沒到期的人）；沒有人觀察得到就回 None。"""
    s = 1.0
    for t in range(L + 1, L + ahead + 1):
        risk = (age >= t).sum()
        if risk == 0: return None
        s *= 1 - (dead & (age == t)).sum() / risk
    return 1 - s


A, D, W = c.age.to_numpy(), c.churned.to_numpy(), c.wait.to_numpy()


def landmark(L, i=slice(None), ahead=12):
    """只留第 L 個月還在的客戶，用當時有沒有串分兩組。"""
    a, d, w = A[i], D[i], W[i]; here = a > L; on = here & (w <= L); off = here & ~(w <= L)
    return on.sum(), off.sum(), gone(a[on], d[on], L, ahead), gone(a[off], d[off], L, ahead)


def spread(L, n=400):
    d = [(lambda x: x[2] - x[3])(landmark(L, r.integers(0, len(c), len(c)))) for _ in range(n)]
    return np.percentile(d, [2.5, 97.5]) * 100


x = cohorts.survival(c.assign(age=c.age - 6)[c.age > 6], 12)[12]
if abs(1 - x - gone(A[A > 6], D[A > 6], 6, 12)) > 1e-9: sys.exit("和共用的存活曲線算出來不一樣")
print("[改從同一天起跑] 站在第幾個月，看之後 12 個月走掉多少；差距是「有串」減「沒串」，括號是 95% 重抽樣區間"); rows = []
for L in (3, 6, 9, 12): na, nb, a, b = landmark(L); lo, hi = spread(L); rows.append([f"第 {L} 個月", na, nb, pct(a, 0), pct(b, 0), f"{round((a - b) * 100):+d}（{round(lo):+d}～{round(hi):+d}）"])
table(rows, ["", "當時有串", "當時沒串", "之後走掉", "之後走掉", "差距（點）"])
na, nb, a, _ = landmark(24); print(f"[邊界] 站在第 24 個月：有串 {na} 家、沒串 {nb} 家，" + ("不是沒有人，是公司收費才三年，沒有人能從第 24 個月再往後看 12 個月" if a is None else pct(a, 0)))
if a is not None: sys.exit("這個邊界應該要被擋下來")
