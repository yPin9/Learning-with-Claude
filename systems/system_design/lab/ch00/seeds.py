"""同一個種子要得到同一個答案；不同種子要看範圍。"""
import subprocess
import sys

sys.path.insert(0, ".")
from sdlab import queueing as q
from sdlab.stats import stable_hash

same = {round(q.mmc_sim(70, .1, 8, 120, seed=5).p(95) * 1000, 3) for _ in range(3)}
print(f"[同種子] 跑三次的 p95 有 {len(same)} 種答案")
p = sorted(round(q.mmc_sim(70, .1, 8, 120, seed=k).p(95) * 1000) for k in range(1, 21))
print(f"[20 個種子] 兩分鐘的 p95 從 {p[0]} ms 到 {p[-1]} ms，中間那個 {p[10]} ms")
code = "print(hash('T0835') % 8)"
got = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout.strip() for _ in range(12)}
print(f"[內建 hash] 'T0835' 分到 8 份中的哪一份？開 12 個新程序，{'每次都一樣' if len(got) == 1 else '答案不只一種'}")
print(f"[stable_hash] 'T0835' → 第 {stable_hash('T0835') % 8} 份，每次都一樣")
sys.exit(0 if len(same) == 1 and len(got) > 1 else 1)
