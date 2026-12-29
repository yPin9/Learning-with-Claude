"""打開工廠：依賴程度的實際強度；再照穩健值造兩個假的混淆。驗證偏 R² 公式是恆等式。--wrong 漏掉分母的 1 − R²，檢查應該變紅。"""
import sys

from common import EVEN, SEEN, est, fit, np, pr2, rest, txt, with_const, world

df, truth = world.card_observational(confounding="hidden")
b, se, n = fit(df)
X = with_const(*[df[c] for c in SEEN])
XD = with_const(df.card, *[df[c] for c in SEEN])
y, d = df.orders.to_numpy(float), df.card.to_numpy(float)


def build(r):
    """造一欄 z：和背景無關，對「誰辦卡」「點幾單」的偏 R² 都剛好是 r。"""
    unit = lambda v: v / v.std()
    noise = rest(np.random.default_rng(0).normal(size=len(y)), np.column_stack([XD, y]))
    return np.sqrt(r) * unit(rest(d, X)) + np.sqrt(1 - r) * (np.sqrt(r) * unit(rest(y, XD)) + np.sqrt(1 - r) * unit(noise))


need = truth.hidden.need.to_numpy()
zero, even = est.robustness(b / se, n), est.robustness(b / se, n, (b - EVEN) / b)
rows, worst = [], 0.0
for name, z in [("need 本身", need), ("exp(0.72 × need)", np.exp(0.72 * need)), ("造的：翻到 0", build(zero)), ("造的：翻到打平點", build(even))]:
    ry, rd = pr2(y, z, XD), pr2(d, z, X)
    long = est.ols(y, np.column_stack([XD, z])).at(1).est
    guess = b - (se * np.sqrt(n) * np.sqrt(ry * rd) if "--wrong" in sys.argv else est.ovb_bias(se, n, ry, rd))
    worst = max(worst, abs(guess - long))
    rows.append([name, f"{100 * rd:.1f}%", f"{100 * ry:.1f}%", f"{guess + 1e-9:.3f}", f"{long + 1e-9:.3f}"])
print(txt.table(rows, ["漏掉的東西", "解釋誰辦卡", "解釋點幾單", "公式算的", "真的補進去"]))
print(f"  兩者最多差 {worst:.1e}：" + ("ok" if worst < 1e-6 else "不合格"))
sys.exit(0 if worst < 1e-6 else 1)
