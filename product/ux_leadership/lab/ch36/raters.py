"""三種面試做法的合成評分：各憑印象、錨定評分表、大家有同一種偏好。真實能力是模擬出來的，現實中永遠看不到。"""
import sys
import numpy as np
sys.path.insert(0, "ch36")
from agree import icc2, kappa2

MODES = {  # 每一項都是作者設定的假設，不是研究數據
    # 做法: (真實能力的權重, 大家共有的偏好, 面試官鬆緊差異, 個人對這位候選人的偏好, 每題雜訊, 評幾題取平均)
    "各憑印象": (0.6, 0.0, 0.5, 0.6, 0.5, 1),
    "錨定評分表": (0.7, 0.0, 0.3, 0.4, 0.6, 4),
    "同一種偏好": (0.2, 1.0, 0.25, 0.3, 0.3, 1),
}
w = lambda s, n: s + " " * max(0, n - sum(2 if ord(c) > 0x2E7F else 1 for c in s))


def draw(rng, mode, n, k=3):
    a, h, lenient, personal, noise, items = MODES[mode]
    t, halo = rng.normal(size=n), rng.normal(size=n)
    base = 3 + a * t[:, None] + h * halo[:, None] + rng.normal(0, lenient, k)[None, :] + rng.normal(0, personal, (n, k))
    s = np.clip(np.round(base[:, :, None] + rng.normal(0, noise, (n, k, items))), 1, 5).mean(2)
    return t, s


if __name__ == "__main__":
    rng = np.random.default_rng(36)
    t, s = draw(rng, "各憑印象", 8)
    print("[一場面試] 8 位候選人 × 3 位面試官，各憑印象給總分（合成）")
    for name, col in zip(("設計主管", "PM", "工程師"), s.T):
        order = " > ".join(f"C{i + 1}" for i in np.argsort(-col, kind="stable")[:3])
        print(f"  {w(name, 10)}" + " ".join(f"{v:.0f}" for v in col) + f"   前三名 {order}")
    k = [kappa2(s[:, i], s[:, j]) for i, j in ((0, 1), (0, 2), (1, 2))]
    print(f"  ICC(2,1)={icc2(s)[0]:.2f}；兩兩加權 kappa＝{'、'.join(f'{v:.2f}' for v in k)}")
    print("[重複 2000 場] 每場 8 人；中位數（5%–95%）")
    print("  " + w("做法", 14) + w("單一面試官一致性 ICC(2,1)", 30) + "三人平均與真實能力的相關")
    for mode in MODES:
        r = [draw(rng, mode, 8) for _ in range(2000)]
        i = [icc2(s)[0] for _, s in r]
        c = [np.corrcoef(t, s.mean(1))[0, 1] for t, s in r]
        q = lambda v: "{1:.2f}（{0:.2f}–{2:.2f}）".format(*np.quantile(v, (.05, .5, .95)))
        print("  " + w(mode, 14) + w(q(i), 30) + q(c))
    print("[候選人數對 ICC 的影響] 錨定評分表，5%–95% 範圍")
    for n in (5, 8, 30):
        i = [icc2(draw(rng, "錨定評分表", n)[1])[0] for _ in range(2000)]
        print(f"  {n:>2} 人：{np.quantile(i, .05):.1f} 到 {np.quantile(i, .95):.1f}".replace("-0.0", "0.0"))
