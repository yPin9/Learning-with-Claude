"""評分者一致性：ICC(2,1)、ICC(2,k)（雙向隨機、絕對一致）與二次加權 kappa。"""
import numpy as np


def icc2(x):
    x = np.asarray(x, float)
    n, k = x.shape  # n 位候選人 × k 位面試官
    m = x.mean()
    msr = k * ((x.mean(1) - m) ** 2).sum() / (n - 1)
    msc = n * ((x.mean(0) - m) ** 2).sum() / (k - 1)
    sse = ((x - x.mean(1, keepdims=True) - x.mean(0, keepdims=True) + m) ** 2).sum()
    mse = sse / ((n - 1) * (k - 1))
    return (msr - mse) / (msr + (k - 1) * mse + k * (msc - mse) / n), (msr - mse) / (msr + (msc - mse) / n)


def kappa2(a, b, cats=5):
    a, b = np.asarray(a, int) - 1, np.asarray(b, int) - 1
    o = np.zeros((cats, cats))
    np.add.at(o, (a, b), 1)
    o /= o.sum()
    e = np.outer(o.sum(1), o.sum(0))
    w = (np.subtract.outer(np.arange(cats), np.arange(cats)) / (cats - 1)) ** 2
    return 1 - (w * o).sum() / (w * e).sum()


if __name__ == "__main__":
    # Shrout 與 Fleiss（1979）的範例：6 個對象 × 4 位評分者，論文報告 ICC(2,1)=.29、ICC(2,4)=.62
    sf = [[9, 2, 5, 8], [6, 1, 3, 2], [8, 4, 6, 8], [7, 1, 2, 6], [10, 5, 6, 9], [6, 2, 4, 7]]
    a, b = icc2(sf)
    print(f"[檢查公式] ICC(2,1)={a:.2f}、ICC(2,4)={b:.2f}（文獻值 .29、.62）")
    print(f"[檢查公式] 兩人完全相同 kappa={kappa2([1, 2, 3, 5], [1, 2, 3, 5]):.2f}；一人永遠比另一人高 1 分 kappa={kappa2([1, 2, 3, 4], [2, 3, 4, 5]):.2f}")
