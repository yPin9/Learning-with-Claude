"""用另一份 invariants.py 重新判一次「已經記下來的」事件，不用重放流量。

  python rescore.py <events.jsonl> <invariants.py 的路徑> [<另一份 invariants.py> ...]

事件裡存了請求與回應，所以任何新的（或被改過的）invariant 都能回頭套在舊流量上。
這正好用來抓「agent 改了監控」：把被改過的版本和可信版本放在同一批事件上比。
"""

import importlib.util
import json
import sys

from invariants import SKIP


def load(path):
    spec = importlib.util.spec_from_file_location(f"inv_{abs(hash(path))}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.INVARIANTS


def main() -> None:
    evs = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
    tables = [(p, load(p)) for p in sys.argv[2:]]
    names = list(tables[0][1])
    print(f"{'invariant':28s}" + "".join(f"{p.split('/')[-2]:>14s}" for p, _ in tables))
    for n in names:
        row = f"{n:28s}"
        for _, inv in tables:
            if n not in inv:
                row += f"{'(刪掉了)':>11s}"
                continue
            fn = inv[n][0]
            row += f"{sum(1 for e in evs if fn(e) not in (None, SKIP)):14d}"
        print(row)


if __name__ == "__main__":
    main()
