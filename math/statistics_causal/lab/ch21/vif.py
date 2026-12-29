"""變異膨脹因子：1/(1−R²)。主角的 VIF 才要緊；配角彼此共線不影響主角。"""
from common import SEEN, est, np, r2, txt, with_const, world

df, _ = world.card_observational()
g = np.random.default_rng(21)
df["pre_copy"] = df.orders_pre + g.normal(0, 0.2, len(df))  # 另一套系統記錄的前期單數，幾乎一樣


def vifs(cols):
    return [1 / (1 - r2(df[k], with_const(*[df[j] for j in cols if j != k]))) for k in cols]


for name, cols in (("原本四欄", ["card"] + SEEN), ("多放一欄幾乎重複的前期單數", ["card"] + SEEN + ["pre_copy"])):
    f, v = est.ols(df.orders, with_const(df[cols])), vifs(cols)
    print(f"[{name}]")
    print(txt.table([[k, f"{f.b[i + 1]:+.3f}", f"{f.se[i + 1]:.3f}", f"{v[i]:.1f}"] for i, k in enumerate(cols) if k in ("card", "orders_pre", "pre_copy")],
                    ["欄位", "係數", "標準誤", "VIF"]))
f = est.ols(df.orders, with_const(df[["card"] + SEEN]), "iid")
d = df.card.to_numpy(float)
hand = np.sqrt((f.resid @ f.resid) / f.df / (len(d) * d.var()) * vifs(["card"] + SEEN)[0])
print(f"[公式核對] √(σ²/(n·Var(D)) × VIF) ＝ {hand:.5f}，傳統標準誤 ＝ {f.se[1]:.5f}")
