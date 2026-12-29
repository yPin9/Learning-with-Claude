"""曝光要記在哪裡？只有三成的人在實驗期間打開過訂房頁，但所有人都被分了組。參數是假設的。"""
import numpy as np

N, SEEN, P0, EFFECT, REPS = 8000, 0.30, 0.60, 0.05, 20000  # 分組人數、打開過訂房頁的比例、舊版完成率、真正的效果、模擬次數
rng = np.random.default_rng(33)


def run(count_all):
    n = N // 2 if count_all else int(N // 2 * SEEN)
    share = SEEN if count_all else 1.0  # 沒打開頁面的人，結果一定是「沒訂到」
    a, b = rng.binomial(n, P0 * share, REPS) / n, rng.binomial(n, (P0 + EFFECT) * share, REPS) / n
    p = (a + b) / 2
    z = (b - a) / np.sqrt(2 * p * (1 - p) / n)
    return n, 100 * (b - a).mean(), (abs(z) > 1.96).mean()


for name, flag in (("登入就記（等於記分組）", True), ("訂房頁真的顯示才記", False)):
    n, d, power = run(flag)
    print(f"  {name}：每組 {n:,} 人，量到平均 {d:+.1f} 個百分點，看得出差別的機會 {power:.0%}")
