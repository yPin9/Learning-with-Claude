"""完全分離：有一欄能完美分開 0 和 1，係數會一路往無限大跑。"""
import warnings

import statsmodels.api as sm

from common import est, np, with_const

x = np.array([0, 1, 1, 2, 2, 3, 5, 6, 6, 7, 8, 9], float)
y = (x >= 4).astype(float)
print("[十二個人] 前期 3 單以下沒有人辦卡，5 單以上全部辦卡")
for k in (1, 2, 5, 10, 20):
    eta = k * (x - 4)
    print(f"  斜率 {k:>2}：對數概似 {np.sum(y * eta - np.logaddexp(0, eta)):.7f}")


def tell(name, y, X):
    try:
        f = est.logit(y, X)
        print(f"  {name}：係數 {f.b.round(2)}")
    except (RuntimeError, np.linalg.LinAlgError) as e:
        print(f"  {name}：{type(e).__name__}")


print("[est.logit]")
with np.errstate(all="ignore"):
    tell("完全分離", y, with_const(x))
    g = np.random.default_rng(22)
    vip, z = np.r_[np.ones(30), np.zeros(970)], g.integers(0, 2, 1000).astype(float)
    card = np.where(vip == 1, 1.0, g.random(1000) < 0.12 + 0.2 * z)  # 30 位 VIP 全部有卡
    tell("只有一格是 100%", card, with_const(z, vip))
print("[statsmodels]")
for name, v, X in (("完全分離", y, with_const(x)), ("只有一格是 100%", card, with_const(z, vip))):
    with warnings.catch_warnings(record=True) as w:
        warnings.simplefilter("always")
        try:
            r = sm.Logit(v, X).fit(disp=0)
            print(f"  {name}：最後一欄係數 {r.params[-1]:.1f}、標準誤 {r.bse[-1]:.0f}；警告 {sorted({i.category.__name__ for i in w})}")
        except Exception as e:
            print(f"  {name}：{type(e).__name__}")
f = est.logit(np.r_[card, 0.5, 0.5], np.vstack([with_const(z, vip), [1, 0, 1], [1, 1, 1]]), w=np.ones(1002))
print(f"[替那一格補兩個半信半疑的人] VIP 係數 {f.b[2]:.2f}（標準誤 {f.se[2]:.2f}）；邀請信 {f.b[1]:.2f}，不放 VIP 時 {est.logit(card[30:], with_const(z[30:])).b[1]:.2f}")
