"""造一批已經知道答案的受訪者，看同樣的估計法猜不猜得回來；以及把兩種人混在一起會得到什麼。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from pslib import data, pricing
from pslib.fmt import pct, table

C = pricing.conjoint(); X_ALL, _ = pricing.cbc_design(C)


def answer(n, betas, r, spread=0.0):
    """n 個人各答 8 題，題目從真的問卷抽。betas：每個人輪流用哪一組喜好；spread：同一組裡人與人的差別。回傳 (X, y)。"""
    if n < 1: raise ValueError("沒有受訪者")
    rid = r.choice(len(C) // 8, n); X = np.concatenate([X_ALL[i * 8:i * 8 + 8] for i in rid]); b = np.repeat([betas[i % len(betas)] * (1 + r.normal(0, spread, 6)) for i in range(n)], 8, axis=0)
    return X, (np.einsum("ijk,ik->ij", X, b) + r.gumbel(size=(len(X), 4))).argmax(1)


def fit(X, y, w=None):
    """多項羅吉特的牛頓法，可以加權。回傳 (係數, 標準誤, 每題的對數機率)。"""
    n, w, b = np.arange(len(y)), np.ones(len(y)) if w is None else w, np.zeros(6)
    for _ in range(30):
        p = pricing.mnl_prob(X, b); m = (p[..., None] * X).sum(1); g = (w[:, None] * (X[n, y] - m)).sum(0); A = (X * np.sqrt(w[:, None] * p)[..., None]).reshape(-1, 6); H = A.T @ A - (w[:, None] * m).T @ m
        s = np.linalg.solve(H, g); b = b + s
        if abs(s).max() < 1e-8: break
    else: raise ValueError("估計沒有收斂")
    return b, np.sqrt(np.diag(np.linalg.inv(H))), np.log(pricing.mnl_prob(X, b)[n, y])


if __name__ == "__main__":
    r = np.random.default_rng(11); true = pricing.mnl_fit(C[C.segment == "連鎖"])[0]; wtp = lambda b: -(b[2] - b[1]) / b[0] * 100
    print(f"[猜得回來嗎] 假裝連鎖的真值就是我們估出來的：AI 比範本多值 {wtp(true):,.0f} 元；人與人的喜好差三成"); rows = []
    for n in (28, 100, 300):
        z = np.array([wtp(fit(*answer(n, [true], r, .3))[0]) for _ in range(200)]); rows.append([f"{n} 人", f"{np.median(z):,.0f}", f"{np.percentile(z, 5):,.0f}～{np.percentile(z, 95):,.0f}", pct((z < 200).mean(), 0)])
    table(rows, ["", "中位數", "九成落在", "猜成不到 200 元的機會"])
    a, b = pricing.mnl_fit(C[C.segment == "單店"])[0], pricing.mnl_fit(C[C.segment == "診所"])[0]; ai = lambda b: -b[2] / b[0] * 100
    print(f"[兩種人混在一起] 真值：一半的人 {ai(a):,.0f} 元、一半的人 {ai(b):,.0f} 元，平均 {(ai(a) + ai(b)) / 2:,.0f} 元"); m = fit(*answer(2000, [a, b], r))[0]; print(f"  2,000 個人合在一起估：{ai(m):,.0f} 元")
    try: answer(0, [a], r)
    except ValueError as e: print(f"[邊界] {e}")
