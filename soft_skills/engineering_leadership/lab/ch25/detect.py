"""失敗率從 10% 變成 20%，一季之後看得出來嗎？"""
import numpy as np

r = np.random.default_rng(25)
N = 20000
print("一季部署幾次｜真的變兩倍時，數字有變高的機會｜高到區間不重疊的機會｜沒變時，數字也變高至少一半的機會")


def interval(k, n, z=1.96):
    p = k / n
    mid, half = (p + z * z / (2 * n)) / (1 + z * z / n), z / (1 + z * z / n) * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return mid - half, mid + half


for n in (20, 40, 100, 400):
    a, b, same = r.binomial(n, .1, N), r.binomial(n, .2, N), r.binomial(n, .1, N)
    clear = interval(b, n)[0] > interval(a, n)[1]
    print(f"  {n:3d} 次        {np.mean(b > a):4.0%}                              {np.mean(clear):4.0%}                      {np.mean((same >= 1.5 * a) & (same > a)):4.0%}")
