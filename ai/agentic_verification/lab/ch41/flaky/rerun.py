"""Ch 41：重跑 N 次統計一個測試的失敗率（每次一個新的 pytest 行程，像 N 次獨立的 CI 執行）。

用法：python rerun.py <test-node-id> --runs N [--vary seed|hashseed|none] [--src DIR] [--out FILE]
  --vary seed     第 i 次加 --hypothesis-seed=i（Hypothesis 的輸入隨 seed 變）
  --vary hashseed 第 i 次設 PYTHONHASHSEED=i（字串雜湊、set 順序隨之變）
  --vary none     什麼都不固定（排程、負載這類不能用 seed 控制的來源）
輸出：逐次結果（P/F）、失敗數、失敗率與 Wilson 95% 區間；--out 把 P/F 序列寫成檔案給 policy.py 用。
"""

import argparse
import math
import os
import subprocess
import sys
from pathlib import Path


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """二項比例的 Wilson 區間；k=0 時上界不是 0（和「三的法則」3/n 同一個量級）。"""
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("node")
    ap.add_argument("--runs", type=int, default=20)
    ap.add_argument("--vary", choices=["seed", "hashseed", "none"], default="none")
    ap.add_argument("--src", default=None, help="受測程式的 src/（放進 PYTHONPATH）")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    here = Path(__file__).resolve().parent
    seq = ""
    for i in range(a.runs):
        env = {k: v for k, v in os.environ.items() if k not in ("CI", "PYTEST_ADDOPTS", "PYTHONHASHSEED")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        if a.src:
            env["PYTHONPATH"] = a.src
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", a.node]
        if a.vary == "seed":
            cmd.append(f"--hypothesis-seed={i}")
        elif a.vary == "hashseed":
            env["PYTHONHASHSEED"] = str(i)
        r = subprocess.run(cmd, cwd=here, env=env, capture_output=True, text=True)
        if r.returncode not in (0, 1):
            sys.exit(f"run {i}: pytest exit {r.returncode}\n{r.stdout[-800:]}{r.stderr[-800:]}")
        seq += "P" if r.returncode == 0 else "F"
    k = seq.count("F")
    lo, hi = wilson(k, a.runs)
    print(f"{a.node}  vary={a.vary}")
    print(f"  {seq}")
    print(f"  失敗 {k}/{a.runs} = {k / a.runs:.0%}；95% 區間 [{lo:.0%}, {hi:.0%}]")
    if a.out:
        a.out.write_text(seq + "\n")


if __name__ == "__main__":
    main()
