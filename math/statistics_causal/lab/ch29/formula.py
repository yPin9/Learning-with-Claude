"""控制結果的後代：b ＝ τ(1−λ) − λ·c/a。先用工廠的機制算，再用模擬掃一遍。--wrong 漏掉後面那一項。"""
import sys

from common import effect, est, np, sim, txt, with_const, world

wrong = "--wrong" in sys.argv


def predict(tau, a, c, s2, v):
    lam = a * a * s2 / (a * a * s2 + v)
    return lam, tau * (1 - lam) - (0 if wrong else lam * c / a)


df, _ = world.card_observational(confounding="observed")
f, A = effect(df), 2 + 1.6 * df.orders + 2.5 * df.card
s2, v = np.var(f.resid), A.mean()  # 卜瓦松的變異＝平均
lam, b = predict(f.b[1], 1.6, 2.5, s2, v)
real = effect(df, ["app_opens"]).b[1]
print(f"[免運卡] 沒控制時 {f.b[1]:+.2f}，λ ＝ {lam:.2f}，公式說控制後 {b:+.2f}，實際迴歸 {real:+.2f}")
bad = abs(b - real) > 0.05
g, rows = np.random.default_rng(290), []
for a, c, name in [(1.6, 2.5, "開 App 次數（X 也直接影響）"), (1.6, 0.0, "滿意度回饋（只受 Y 影響）"), (0.3, 2.5, "收到推播（幾乎只受 X 影響）")]:
    d = g.integers(0, 2, 400_000)
    y = 0.57 * d + g.normal(0, 1.8, len(d))
    z = a * y + c * d + g.normal(0, 2.4, len(d))
    lam, b = predict(0.57, a, c, 1.8 ** 2, 2.4 ** 2)
    got = est.ols(y, with_const(d, z)).b[1]
    bad |= abs(got - b) > 0.03
    rows.append([name, f"{a}", f"{c}", f"{lam:.2f}", f"{b:+.2f}", f"{got:+.2f}"])
print(txt.table(rows, ["控制的變數（真正的效果 +0.57）", "a", "c", "λ", "公式", "模擬"]))
print("  公式和實際" + ("對不上" if bad else "相符  ok"))
sys.exit(int(bad))
