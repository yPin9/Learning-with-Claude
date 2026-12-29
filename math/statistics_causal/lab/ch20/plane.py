"""四個背景欄一起放進去，重現 Ch 1 的 1.42；三種算法對答案。--wrong 忘記放常數欄，應該變紅。"""
import statsmodels.api as sm

from common import SEEN, est, np, solve, sys, txt, with_const, world

df, _ = world.card_observational()
y = df.orders.to_numpy(float)
X = with_const(df.card, df[SEEN])
mine = solve(y, X[:, 1:] if "--wrong" in sys.argv else X)
mine = mine[0] if "--wrong" in sys.argv else mine[1]
lib, ref = est.ols(y, X), sm.OLS(y, X).fit()
print("  欄位          係數  （一欄多 1，其他欄不動，預測的單數差多少）")
for name, v in zip(["截距", "有卡", "前期每一單", "註冊每一個月", "每遠一公里", "地址是辦公室"], lib.b):
    print(f"  {txt.pad(name, 12)}{v:+7.3f}")
ok = np.allclose([mine, lib.b[1]], ref.params[1], atol=1e-6)
print(f"[對答案] 有卡的係數：自己解 {mine:.4f}、est.ols {lib.b[1]:.4f}、statsmodels {ref.params[1]:.4f}  {'ok' if ok else '不符'}")
print(f"  殘差和六欄都垂直：{bool(np.abs(X.T @ lib.resid).max() / len(y) < 1e-9)}")
g = df.groupby(SEEN).card.transform("nunique") == 2
print(f"[真的有替身嗎] 四欄完全相同、而且有卡沒卡都有的組合：涵蓋 {df.card[g].sum():,} 位持卡人，占 {100 * df.card[g].sum() / df.card.sum():.0f}%")
sys.exit(not ok)
