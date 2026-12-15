"""Ch 41：把同一串真實的 P/F 結果，分別套上三種 CI 處理策略，看「真 bug 的訊號」剩多少。

用法：python policy.py <P/F 序列檔> [--attempts 3] [--quarantine 0.10 --window 10]
序列的第 i 個字元是第 i 次獨立執行（例如 --hypothesis-seed=i）的結果。
  single      ：每次 CI 只跑一次（第 k 次 CI 用第 k 個結果）
  retry       ：失敗就重跑，最多 --attempts 次，任何一次過就算過（第 k 次 CI 用第 k*A .. k*A+A-1 個結果）
  quarantine  ：flakiness 監控看前 --window 次 CI 期間的全部嘗試（window×A 次），失敗率超過門檻
                就把測試移出必要檢查；之後的失敗都不擋（門檻是判斷值，不是任何來源給的數字）
"""

import argparse
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("seq", type=Path)
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--quarantine", type=float, default=0.05)
    ap.add_argument("--window", type=int, default=10)
    a = ap.parse_args()
    s = a.seq.read_text().strip()
    A = a.attempts
    n_ci = len(s) // A                                  # 三種策略都比較同樣次數的 CI
    single = [s[k] for k in range(n_ci)]
    retry = ["F" if s[k * A:(k + 1) * A] == "F" * A else "P" for k in range(n_ci)]
    early = s[: a.window * A]
    q_on = early.count("F") / len(early) > a.quarantine
    quar = single[: a.window] + (["P"] * (n_ci - a.window) if q_on else single[a.window:])
    p = s.count("F") / len(s)
    print(f"原始結果 {len(s)} 次，失敗 {s.count('F')}（{p:.0%}）；比較 {n_ci} 次 CI")
    print(f"  single              擋下 {single.count('F'):>2}/{n_ci}")
    print(f"  retry ×{A}            擋下 {retry.count('F'):>2}/{n_ci}   （若各次獨立，理論值 p^{A} = {p ** A:.2%}）")
    note = f"監控期 {len(early)} 次嘗試失敗率 {early.count('F') / len(early):.0%} > {a.quarantine:.0%} → 隔離" if q_on else "未觸發隔離"
    print(f"  quarantine          擋下 {quar.count('F'):>2}/{n_ci}   （{note}）")


if __name__ == "__main__":
    main()
