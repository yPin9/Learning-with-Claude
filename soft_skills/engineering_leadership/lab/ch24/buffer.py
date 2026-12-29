"""緩衝放在每一件，還是放在最後一起用？倍數從自己的舊帳重抽。"""
import numpy as np

from record import C, ratio

R = np.array([ratio(r) for r in C])
rng = np.random.default_rng(24)
JOBS, N = 8, 20000
print(f"{JOBS} 件連著做，每件五成估計都是 10 天，共 80 天")
print(f"  每一件都加到九成：{np.percentile(R, 90) * 10 * JOBS:.0f} 天")
alone = rng.choice(R, (N, JOBS)).sum(1) * 10
shared = rng.choice(R, N)[:, None]          # 整批共用同一個運氣（例如同一個人不在、同一個環境壞掉）
mix = np.where(rng.random((N, JOBS)) < .5, shared, rng.choice(R, (N, JOBS))).sum(1) * 10
for name, t in (("各件的運氣互不相干", alone), ("一半的運氣是共用的", mix), ("全部一起好或一起壞", shared[:, 0] * 10 * JOBS)):
    print(f"  緩衝放最後，{name}：五成 {np.percentile(t, 50):.0f} 天｜九成 {np.percentile(t, 90):.0f} 天")
