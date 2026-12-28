"""任務層級的三個指標：成功率、時間、SEQ。v1 與 v2 各 8 位不同的參與者（合成）。"""
import csv
import numpy as np
from scipy import stats

rows = list(csv.DictReader(open("data/usability_sessions.csv", encoding="utf-8")))


def wald(x, n, z=1.96):  # 調整 Wald（Agresti–Coull）：小樣本用，見 Ch 6
    nn, p = n + z * z, (x + z * z / 2) / (n + z * z)
    h = z * (p * (1 - p) / nn) ** 0.5
    return max(0, p - h), min(1, p + h)


print("任務 版本  成功  95% 區間     成功者秒數(幾何平均)  SEQ 平均  SEQ(成功/失敗)")
for t in ("T1", "T2", "T3", "T4"):
    for v in ("v1", "v2"):
        g = [r for r in rows if r["version"] == v and r["task"] == t]
        ok = [r for r in g if r["success"] == "1"]
        no = [r for r in g if r["success"] == "0"]
        lo, hi = wald(len(ok), len(g))
        seq = lambda a: f"{np.mean([int(r['seq_1to7']) for r in a]):.1f}" if a else "—"
        sec = stats.gmean([int(r["seconds"]) for r in ok])
        print(f"{t}   {v}    {len(ok)}/8   {lo:4.0%}–{hi:4.0%}   {sec:8.0f}{'':14}{seq(g):>6}     {seq(ok)}／{seq(no)}")

print("\n[v1 對 v2 的成功人數，Fisher 精確檢定]")
for t in ("T1", "T2", "T3", "T4", "合計"):
    n = {v: [int(r["success"]) for r in rows if r["version"] == v and (t == "合計" or r["task"] == t)] for v in ("v1", "v2")}
    a, b = sum(n["v1"]), sum(n["v2"])
    N = len(n["v1"])
    note = "　← 同一人做四題，不是 32 個獨立樣本，p 偏樂觀" if t == "合計" else ""
    print(f"  {t}  {a}/{N} → {b}/{N}  p={stats.fisher_exact([[a, N - a], [b, N - b]]).pvalue:.4f}{note}")
per = {v: [sum(int(r["success"]) for r in rows if r["version"] == v and r["participant"] == p)
           for p in sorted({r["participant"] for r in rows if r["version"] == v})] for v in ("v1", "v2")}
print("  每人完成幾題", per)
print(f"  以人為單位比（精確排列檢定） p={stats.permutation_test((per['v1'], per['v2']), lambda a, b: np.mean(b) - np.mean(a), n_resamples=99999).pvalue:.4f}")
