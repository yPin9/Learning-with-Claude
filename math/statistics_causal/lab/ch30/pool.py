"""自己寫的加權，和 est.ipw、est.aipw 對答案；再檢查加權後的平衡表。--wrong 把持卡與未持卡的權重寫反。"""
import sys

from common import SEEN, est, np, outcome, score, world

df, _ = world.card_observational(confounding="observed")
y, t, e = df.orders.to_numpy(float), df.card.to_numpy(), score(df)
w = np.where(t == 1, 1 / e, 1 / (1 - e))                       # 代表幾個人
if "--wrong" in sys.argv:
    w = np.where(t == 1, 1 / (1 - e), 1 / e)
mean = lambda d: (w * y)[t == d].sum() / w[t == d].sum()
mine = mean(1) - mean(0)
m1, m0 = outcome(df, 1), outcome(df, 0)
fix = m1 - m0 + np.where(t == 1, (y - m1) * w, -(y - m0) * w)  # 模型猜的差 ＋ 用權重補回猜錯的部分
print(f"  自己寫的加權 {mine:.4f}、est.ipw {est.ipw(y, t, e).est:.4f}；雙重穩健 {fix.mean():.4f}、est.aipw {est.aipw(y, t, e, m1, m0).est:.4f}")
worst = max(abs(est.smd(df[c], t, w)) for c in SEEN)
ok = np.isclose(mine, est.ipw(y, t, e).est) and np.isclose(fix.mean(), est.aipw(y, t, e, m1, m0).est) and worst < 0.1
print(f"  加權後最不平衡的一欄差 {worst:.2f} 個標準差：" + ("ok" if ok else "不合格"))
sys.exit(0 if ok else 1)
