"""讀監控層寫出的 events.jsonl，算違反率、誤報/漏報、SLO 與 error budget。

  python report.py rates  <events.jsonl>
  python report.py matrix <orig/events.jsonl> <fixed/events.jsonl>
  python report.py slo    <events.jsonl> [--kinds correct,too_strict] [--target 0.999]
"""

import argparse
import json
from collections import Counter

from invariants import INVARIANTS
from spec_oracle import truth

TARGETS = {  # 每條 invariant 原本想抓哪些 bug（用來算漏報）
    "split.conservation": {"B2"}, "split.conservation_parsed": {"B2"},
    "split.fair_same_weight": {"B1"}, "split.all_within_one": {"B1"},
    "split.only_valueerror": {"B8"}, "split.weight_shape": {"B9"},
    "settle.positive": {"B5"}, "settle.nonneg": {"B5"},
}


def load(path):
    return [json.loads(line) for line in open(path, encoding="utf-8")]


def rates(evs):
    by_route = Counter((e["route"], e["outcome"], e["exception"]) for e in evs)
    print(f"請求 {len(evs)} 筆；監控自身錯誤 {sum(1 for e in evs if e['monitor_error'])} 筆")
    for (route, outcome, exc), n in sorted(by_route.items(), key=lambda kv: (kv[0][0], kv[0][1], kv[0][2] or "")):
        print(f"  {route:8s} {outcome:9s} {exc or '':18s} {n:4d}")
    print(f"\n{'invariant':28s} {'kind':12s} {'檢查':>5s} {'違反':>5s} {'違反率':>8s}")
    for name, (_, kind) in INVARIANTS.items():
        checked = sum(1 for e in evs if e["checks"].get(name) in ("pass", "fail"))
        failed = sum(1 for e in evs if e["checks"].get(name) == "fail")
        rate = f"{failed / checked:7.1%}" if checked else "     -"
        print(f"{name:28s} {kind:12s} {checked:5d} {failed:5d} {rate:>8s}")


def matrix(orig, fixed):
    labels = {e["request_id"]: truth(e) for e in orig}
    bugs = Counter(b for s in labels.values() for b in s)
    fixed_labels = Counter(b for e in fixed for b in truth(e))
    print("標準答案（spec_oracle.py）觸發 bug 的請求數：orig", dict(sorted(bugs.items())),
          "| fixed", dict(sorted(fixed_labels.items())) or "{}")
    print(f"\n{'invariant':28s} {'kind':12s} {'目標':5s} {'抓到':>9s} {'漏報':>5s} {'誤報(orig)':>10s} {'誤報(fixed)':>11s}")
    for name, (_, kind) in INVARIANTS.items():
        tgt = TARGETS.get(name)
        fired = {e["request_id"] for e in orig if e["checks"].get(name) == "fail"}
        fp_orig = sum(1 for r in fired if not labels[r])
        fp_fixed = sum(1 for e in fixed if e["checks"].get(name) == "fail" and not truth(e))
        if tgt:
            should = {r for r, s in labels.items() if s & tgt}
            caught, missed = len(should & fired), len(should - fired)
            print(f"{name:28s} {kind:12s} {','.join(sorted(tgt)):5s} {caught:4d}/{len(should):<4d} {missed:5d} {fp_orig:10d} {fp_fixed:11d}")
        else:
            print(f"{name:28s} {kind:12s} {'-':5s} {len(fired):>9d} {'-':>5s} {fp_orig:10d} {fp_fixed:11d}")


def slo(evs, kinds, target):
    """事件式 SLI（Observability Engineering 第 12 章的 event-based SLI）。
    黑箱：只看客戶端有沒有拿到回應。白箱：規格要求的拒絕（ValueError，本該是 4xx）不算進分母；
    其餘請求算「好」= 有回應、且 kinds 裡的 invariant 都沒違反。"""
    use = {n for n, (_, k) in INVARIANTS.items() if k in kinds}
    total = len(evs)
    no_resp = sum(1 for e in evs if e["status"] is None)
    print(f"黑箱 SLI（有回應 / 全部）= {total - no_resp}/{total} = {(total - no_resp) / total:.2%}")
    elig = [e for e in evs if e["exception"] != "ValueError"]
    bad_exc = sum(1 for e in elig if e["status"] is None)
    bad_inv = sum(1 for e in elig if e["status"] is not None and use & e["violations"].keys())
    bad, n = bad_exc + bad_inv, len(elig)
    err, budget = bad / n, (1 - target) * n
    print(f"白箱 SLI：分母排除 {total - n} 筆規格內的拒絕（ValueError）→ {n} 筆；"
          f"規格外例外 {bad_exc} + 違反 {sorted(kinds)} 類 invariant {bad_inv} = 壞事件 {bad}")
    print(f"  SLI = {1 - err:.2%}；SLO {target:.1%} → error budget = {1 - target:.1%} × {n} = {budget:.2f} 筆")
    print(f"  burn rate = {err:.4f} / {1 - target:.4f} = {err / (1 - target):.1f}", end="")
    print(f"；30 天的預算 {30 * 24 / (err / (1 - target)):.1f} 小時用完" if err else "；預算沒動")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["rates", "matrix", "slo"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--kinds", default="correct")
    ap.add_argument("--target", type=float, default=0.999)
    a = ap.parse_args()
    if a.cmd == "rates":
        rates(load(a.files[0]))
    elif a.cmd == "matrix":
        matrix(load(a.files[0]), load(a.files[1]))
    else:
        slo(load(a.files[0]), set(a.kinds.split(",")), a.target)


if __name__ == "__main__":
    main()
