"""相關係數是 0，但知道一個就知道另一個。"""
import numpy as np

from common import txt

x = np.array([-2, -1, 0, 1, 2])  # 離晚餐尖峰幾小時，五種各五分之一
y = np.array([26, 30, 42, 30, 26])  # 送達分鐘
cov = (x * y).mean() - x.mean() * y.mean()
print(txt.table([["送達分鐘"] + [str(v) for v in y]], ["離尖峰幾小時"] + [f"{v:+d}" for v in x]))
print(f"Cov = {cov:.1f}，相關係數 = {cov / x.std() / y.std():.1f}")
print(f"不知道時段，猜 {y.mean():.1f} 分，標準差 {y.std():.1f}；知道時段，標準差 0.0")
