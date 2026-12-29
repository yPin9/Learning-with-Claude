"""短的係數 ＝ 長的係數 ＋ γ × δ。這是恆等式，不是近似。--wrong 忘了在 δ 那條迴歸放背景欄。"""
from common import SEEN, coupon, est, np, sys, txt, with_const, world

wrong, bad = "--wrong" in sys.argv, 0


def check(name, y, d, u, *Z):
    """Z 是兩條迴歸都有的背景欄；u 是被漏掉的那一欄。"""
    global bad
    short = est.ols(y, with_const(d, *Z)).b[1]
    long = est.ols(y, with_const(d, u, *Z)).b
    delta = est.ols(u, with_const(d, *([] if wrong else Z))).b[1]
    total = long[1] + long[2] * delta
    bad += abs(short - total) > 1e-8
    return [name, f"{long[1]:+.3f}", f"{long[2]:+.3f}", f"{delta:+.3f}", f"{long[2] * delta:+.3f}", f"{total:+.3f}", f"{short:+.3f}", "ok" if abs(short - total) < 1e-8 else "不符"]


q = coupon()
df, truth = world.card_observational()
need = truth.hidden.need
rows = [check("回流券，漏掉前期單數", q.orders, q.sent, q.orders_pre), check("免運卡，漏掉前期單數", df.orders, df.card, df.orders_pre),
        check("免運卡加四欄，漏掉依賴程度", df.orders, df.card, np.exp(0.72 * need), df[SEEN])]
print(txt.table(rows, ["", "長的係數", "γ", "δ", "γ×δ", "長＋γδ", "短的係數", ""]))
f = est.ols(df.orders, with_const(df.card, np.exp(0.72 * need), df[SEEN]))
print(f"[把依賴程度放進去] 有卡 {f.at(1)}；真值 ATE {truth['ATE']:.2f}、ATT {truth['ATT']:.2f}")
sys.exit(bool(bad))
