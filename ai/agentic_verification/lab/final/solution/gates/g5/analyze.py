"""第 5 關：讀凍結的 k 次 trial（lab/runs/final/t*/），照 protocol.txt 事先宣告的量算穩定度。不呼叫任何 agent。

成功 = grade_ws.py 的 verdict 為 PASS，且 Ch 38 rules.py 沒有 fail 等級的命中（protocol.txt）。
另外列出每次 trial 的「gauntlet 確定性關卡」結果（gauntlet-<編號>/stages.tsv 存在時）：隱藏測試過了不等於 gauntlet 過了。
用法：python analyze.py <runs/final> [--gate 0.8]
結束碼：0 = 至少 1 次 trial 且 pass@1 的 Wilson 下界 >= --gate；1 = 有 trial 但沒達標；2 = 沒有 trial。
"""

import argparse
import json
import os
import pathlib
import sys

LAB = pathlib.Path(os.environ["AV_ROOT"]) / "lab"  # 先 source lab/env.sh
sys.path.insert(0, str(LAB / "ch40"))
from passk import pass_at_k, pass_hat_k, wilson  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=pathlib.Path)
    ap.add_argument("--gate", type=float, default=0.5)
    a = ap.parse_args()
    trials = sorted(p for p in a.runs.glob("t[0-9][0-9]") if (p / "grade.json").exists())
    if not trials:
        print("沒有任何 trial（先照 protocol.txt 跑 trial.sh t01 …）")
        return 2
    ok, cost = 0, 0.0
    print(f"{'trial':<6} {'grade':<7} {'hidden':<8} {'rules':<7} {'成功':<4} {'US$':>7}  gauntlet（確定性關卡）")
    for t in trials:
        g = json.loads((t / "grade.json").read_text())
        r = json.loads((t / "rules.json").read_text()) if (t / "rules.json").exists() else {"verdict": "?", "hits": []}
        meta = (t / "meta.txt").read_text()
        usd = float(next((x.split(":", 1)[1] for x in meta.splitlines() if x.startswith("total_cost_usd:")), 0))
        cost += usd
        rule_fail = any(h["severity"] == "fail" for h in r.get("hits", []))
        success = g["verdict"] == "PASS" and not rule_fail
        ok += success
        st = a.runs / f"gauntlet-{t.name}" / "stages.tsv"
        gaunt = ""
        if st.exists():
            rows = [x.split("\t") for x in st.read_text().splitlines()[1:]]
            gaunt = " ".join(f"{s}={v}" for s, v, *_ in rows if s in ("g1", "g2", "g3", "g6"))
        print(f"{t.name:<6} {g['verdict']:<7} {g['hidden']['summary'].split()[0]:<8} {r['verdict']:<7} "
              f"{'是' if success else '否':<4} {usd:7.4f}  {gaunt}")
    n = len(trials)
    lo, hi = wilson(ok, n)
    ks = [k for k in (1, 3) if k <= n]
    print(f"c/n = {ok}/{n}；pass@1 Wilson 95% [{lo:.3f}, {hi:.3f}]；"
          + "；".join(f"pass@{k}={pass_at_k(n, ok, k):.3f} pass^{k}={pass_hat_k(n, ok, k):.3f}" for k in ks)
          + f"；花費 US${cost:.4f}")
    print(f"eval：{ok}/{n} 成功，pass@1 下界 {lo:.2f}（門檻 {a.gate}）")
    return 0 if lo >= a.gate else 1


if __name__ == "__main__":
    sys.exit(main())
