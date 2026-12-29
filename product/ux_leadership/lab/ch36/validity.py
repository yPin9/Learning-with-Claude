"""效度係數翻成錄取結果：從 5 位候選人裡挑分數最高的一位。假設分數與日後表現是雙變量常態。"""
import numpy as np
rng = np.random.default_rng(1998)
N, C = 200_000, 5
perf = rng.normal(size=(N, C))
z = rng.normal(size=(N, C))
print("效度   挑到五人中最好的   挑到後段兩名   來源")
for r, src in [(0.00, "抽籤"), (0.07, "工作年資"), (0.19, "非結構化面試"), (0.33, "工作樣本"), (0.42, "結構化面試"),
               (0.18, "結構化面試，80% 區間低端"), (0.66, "結構化面試，80% 區間高端")]:
    score = r * perf + np.sqrt(1 - r * r) * z
    pick = score.argmax(1)
    rank = (perf > perf[np.arange(N), pick][:, None]).sum(1)  # 0＝最好
    print(f"{r:.2f}        {(rank == 0).mean():>4.0%}              {(rank >= 3).mean():>4.0%}         {src}")
