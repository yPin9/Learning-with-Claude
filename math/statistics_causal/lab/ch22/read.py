"""係數怎麼念：同一個係數，對不同的人是不同的百分點。"""
from common import card_model, est, np, prob, txt, world

df, _ = world.card_observational()
y, X = card_model(df)
f = est.logit(y, X)
rows = []
for a in (0, 1, 3, 6, 12):
    me = X.mean(0)
    me[1] = np.log1p(a)
    far = me.copy()
    far[2] += 1
    p, q = prob(me @ f.b), prob(far @ f.b)
    rows.append([f"{a}", f"{p:.1%}", f"{q:.1%}", f"{100 * (q - p):+.2f}", f"{(q / (1 - q)) / (p / (1 - p)):.2f}"])
print("[遠一公里] 其他欄取平均")
print(txt.table(rows, ["前期單數", "原本機率", "遠一公里", "百分點", "勝算比"]))
p, far = prob(X @ f.b), X.copy()
far[:, 2] += 1
print(f"[平均邊際效果] 每個人都遠一公里，平均 {100 * (prob(far @ f.b) - p).mean():+.2f} 個百分點；近似公式 係數×平均 p(1−p) ＝ {100 * f.b[2] * (p * (1 - p)).mean():+.2f}")
print(f"  最多不會超過 係數÷4 ＝ {100 * f.b[2] / 4:.1f} 個百分點（p＝50% 的人）")
ols = est.ols(y, X)
q = X @ ols.b
print(f"[換成直線] 距離的係數 {100 * ols.b[2]:+.2f} 個百分點；預測最低 {q.min():.1%}、最高 {q.max():.1%}，低於 0 的有 {(q < 0).mean():.0%} 的人")
