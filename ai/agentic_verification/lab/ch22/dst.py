"""Ch 22 的命令列入口。

  python dst.py one   --version v1 --faults quiet --seed 7 [--trace] [--leaky]
  python dst.py sweep --version v1 --faults quiet --seeds 0:1000
  python dst.py rate  --version v2 --drops 0,0.01,0.05,0.2 --seeds 0:1000
  python dst.py fingerprint --version v1 --seeds 0:200 [--leaky]   # 把每條軌跡的雜湊再雜湊成一個指紋
"""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from dataclasses import replace

from ledger import LOSSY, QUIET, THINK, run

PROFILES = {"quiet": QUIET, "lossy": LOSSY}


def seeds(spec: str) -> range:
    lo, hi = spec.split(":")
    return range(int(lo), int(hi))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["one", "sweep", "rate", "fingerprint"])
    ap.add_argument("--version", default="v1")
    ap.add_argument("--faults", default="quiet", choices=PROFILES)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--seeds", default="0:1000")
    ap.add_argument("--drops", default="0,0.01,0.05,0.2")
    ap.add_argument("--trace", action="store_true")
    ap.add_argument("--leaky", action="store_true")
    ap.add_argument("--think", type=int, default=THINK, help="兩筆之間的打字空檔上限（毫秒）；調小 = 更密集")
    a = ap.parse_args()
    faults = PROFILES[a.faults]

    if a.cmd == "one":
        r = run(a.seed, a.version, faults, leaky=a.leaky, think=a.think)
        if a.trace:
            print("\n".join(r.sim.trace))
        print(f"seed={a.seed} version={a.version} faults={a.faults} events={len(r.sim.trace)} "
              f"sim_time={r.sim.now}ms trace={r.sim.trace_hash()}")
        print("violations:", r.violations or "none")
        for d in r.detail:
            print("  ", d)
        return

    if a.cmd == "fingerprint":
        h = hashlib.sha256()
        outcomes: Counter[str] = Counter()
        for s in seeds(a.seeds):
            r = run(s, a.version, faults, leaky=a.leaky)
            h.update(r.sim.trace_hash().encode())
            outcomes["fail" if r.violations else "pass"] += 1
        print(f"version={a.version} faults={a.faults} seeds={a.seeds} leaky={a.leaky}: "
              f"fingerprint={h.hexdigest()[:12]} {dict(sorted(outcomes.items()))}")
        return

    if a.cmd == "sweep":
        tags: Counter[str] = Counter()
        bad: list[int] = []
        rs = seeds(a.seeds)
        simulated = 0
        for s in rs:
            r = run(s, a.version, faults, think=a.think)
            simulated += r.sim.now
            if r.violations:
                bad.append(s)
                tags.update(r.violations)
        print(f"version={a.version} faults={a.faults} seeds={a.seeds}: "
              f"{'think=' + str(a.think) + ' ' if a.think != THINK else ''}{len(bad)}/{len(rs)} failed (simulated {simulated / 1000:.0f}s in total)")
        for t, n in sorted(tags.items()):
            print(f"  {t:<10} {n}")
        if bad:
            print("  first failing seeds:", bad[:8])
        return

    for p in [float(x) for x in a.drops.split(",")]:
        f = replace(faults, drop=p)
        rs = seeds(a.seeds)
        results = [run(s, a.version, f, think=a.think).violations for s in rs]
        fails = Counter(t for v in results for t in v)
        n = sum(1 for v in results if v)
        print(f"drop={p:<5} {n:4d}/{len(rs)} failed  " + " ".join(f"{t}={c}" for t, c in sorted(fails.items())))


if __name__ == "__main__":
    main()
