"""類別欄位：四十個營運區變成三十九個 0／1 欄。放滿四十個會怎樣？"""
import warnings

from common import SEEN, est, np, world

warnings.filterwarnings("ignore")
df, _ = world.card_observational()
y, d = df.orders.to_numpy(float), df.card.to_numpy(float)
base = np.column_stack([d, np.ones(len(y)), df[SEEN]])
R, full = est.dummies(df.region), est.dummies(df.region, drop=False)
f = est.ols(y, np.column_stack([base, R]))
print(f"[加營運區] 有卡的係數 {est.ols(y, base).b[0]:.3f} → {f.b[0]:.3f}")
print(f"  第 1 區 {f.b[6]:+.3f}：和第 0 區（被省略的基準）比，其他欄相同時的差別")
within = lambda v: v - (full.T @ v / full.sum(0))[df.region]
b = est.ols(within(y), np.column_stack([within(c) for c in base.T if c.std() > 0])).b[0]
print(f"  不放虛擬變數，改成每一欄先減掉自己那一區的平均：{b:.3f}")
g = est.ols(y, np.column_stack([base, full]))
print(f"[放滿四十個，又有常數欄] 欄數 {base.shape[1] + 40}，真正獨立的欄數 {np.linalg.matrix_rank(np.column_stack([base, full]))}")
print(f"  硬算出來的有卡係數 {g.b[0]:.1f}、標準誤 {g.se[0]}，沒有任何錯誤訊息")
