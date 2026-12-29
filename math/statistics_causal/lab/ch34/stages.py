"""兩階段最小平方法：先用邀請信猜誰有卡，再用猜的卡去解釋單數。三種算法對答案。"""
import warnings

from common import est, load, np, txt
from statsmodels.sandbox.regression.gmm import IV2SLS

warnings.filterwarnings("ignore")
z, d, y, df, truth = load()
one, bg = np.ones((len(y), 1)), df[["orders_pre", "tenure", "dist", "office"]].to_numpy(float)
rows = []
for name, C in (("不放背景", one), ("放四欄背景", np.column_stack([one, bg]))):
    Z, D = np.column_stack([z, C]), np.column_stack([d, C])
    guess = Z @ np.linalg.lstsq(Z, d, rcond=None)[0]  # 第一階段：只留下「被信推動」的那部分變動
    two = est.ols(y, np.column_stack([guess, C])).at(0)  # 第二階段
    e, _ = est.iv(y, d, z, None if C is one else bg)
    s = IV2SLS(y, D, Z).fit()
    rows.append([name, f"{two.est:.4f}", f"{e.est:.4f}", f"{s.params[0]:.4f}", f"{two.se:.4f}", f"{e.se:.4f}", f"{s.bse[0]:.4f}"])
print(txt.table(rows, ["", "手做兩階段", "est.iv", "statsmodels", "標準誤：手做", "est.iv", "statsmodels"]))
