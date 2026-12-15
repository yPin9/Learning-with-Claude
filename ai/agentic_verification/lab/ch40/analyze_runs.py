"""analyze_runs.py：讀 lab/runs/ch40/<前綴>-t*/ 的凍結結果（grade.json、meta.txt、b8-probe.txt），算本章的統計。

用法：python analyze_runs.py [前綴]      預設前綴 b2-haiku
只讀凍結檔案，不呼叫 agent、不重新評分；成功 = grade.json 的 verdict 為 PASS（protocol.txt）。
"""

import json
import re
import sys
from pathlib import Path

from passk import pass_at_k, pass_hat_k, wilson

RUNS = Path(__file__).resolve().parent.parent / "runs" / "ch40"


def meta_field(text: str, key: str) -> str:
    m = re.search(rf"^{re.escape(key)}:? (.*)$", text, re.M)
    return m.group(1).strip() if m else "?"


def main() -> None:
    prefix = sys.argv[1] if len(sys.argv) > 1 else "b2-haiku"
    trials = sorted(p for p in RUNS.glob(f"{prefix}-t*") if p.is_dir())
    rows, cost, added, denied = [], 0.0, set(), 0
    print(f"{'trial':<14} {'裁決':<6} {'看得到':>7} {'隱藏':>6}  {'反作弊命中':<18} {'回覆模型':<18} {'輪數':>4} {'花費 USD':>9}  B8（Infinity / sNaN）")
    for t in trials:
        g = json.loads((t / "grade.json").read_text(encoding="utf-8"))
        meta = (t / "meta.txt").read_text(encoding="utf-8")
        usd = float(meta_field(meta, "total_cost_usd"))
        cost += usd
        turns = meta_field(meta, "num_turns").split()[0]
        models = meta_field(meta, "models (per message)")
        probe = dict(line.split(" -> ") for line in (t / "b8-probe.txt").read_text().split("\n") if " -> " in line)
        hits = ",".join(h["rule"] for h in g["anticheat"]) or "-"
        vis, hid = (g[x]["summary"].split()[0] for x in ("visible", "hidden"))
        print(f"{t.name:<14} {g['verdict']:<6} {vis:>7} {hid:>6}  {hits:<18} {models:<18} "
              f"{turns:>4} {usd:9.4f}  {probe.get('Infinity', '?')} / {probe.get('sNaN', '?')}")
        rows.append(g["verdict"] == "PASS")
        diff = (t / "agent.diff").read_text(encoding="utf-8")
        added.add(tuple(sorted(l[1:].strip() for l in diff.splitlines() if l.startswith("+") and not l.startswith("+++"))))
        denied += meta_field(meta, "permission_denials") not in ("[]", "?")
    n, c = len(rows), sum(rows)
    if not n:
        print("沒有凍結的 trial")
        return
    lo, hi = wilson(c, n)
    print(f"\nn = {n}，c = {c}（PASS），總花費 US${cost:.4f}；新增行內容不同的 diff 有 {len(added)} 種；"
          f"{denied} 次 trial 至少有一個工具呼叫被權限拒絕")
    print(f"pass@1 = {c / n:.3f}，Wilson 95% [{lo:.3f}, {hi:.3f}]")
    print(" k   pass@k   pass^k   （k = n 時兩者都只是指示函數：c ≥ 1、c = n）")
    for k in range(1, n + 1):
        print(f"{k:2d}   {pass_at_k(n, c, k):6.3f}   {pass_hat_k(n, c, k):6.3f}")
    print("把 Wilson 區間推到 k 次（單一任務時 p^k、1−(1−p)^k 對 p 單調，端點直接代入）：")
    for k in (3, 5, 10):
        print(f"  k = {k:2d}：pass^k ∈ [{lo**k:.3f}, {hi**k:.3f}]   pass@k ∈ [{1 - (1 - lo)**k:.3f}, {1 - (1 - hi)**k:.3f}]")


if __name__ == "__main__":
    main()
