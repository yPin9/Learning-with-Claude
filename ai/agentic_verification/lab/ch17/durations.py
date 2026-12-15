"""成本拆解：每種結果的 mutant 合計花了多少時間。

用法：python durations.py mutmut <專案目錄>          （讀 mutants/**/*.py.meta 的 durations_by_key）
      python durations.py cargo <mutants.out 目錄>   （讀 outcomes.json 每個 mutant 的 Build/Test 階段）
mutmut 平行執行，合計是各子行程時間的總和，會大於牆鐘時間；cargo-mutants 預設一次一個，合計約等於牆鐘時間。
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

kind, root = sys.argv[1], Path(sys.argv[2])
agg: dict[str, list[float]] = defaultdict(lambda: [0, 0.0, 0.0])
if kind == "mutmut":
    from mutmut.stats import status_by_exit_code

    for meta in root.joinpath("mutants").rglob("*.py.meta"):
        j = json.loads(meta.read_text())
        for k, v in j["exit_code_by_key"].items():
            a = agg[status_by_exit_code[v]]
            a[0] += 1
            a[2] += j.get("durations_by_key", {}).get(k) or 0
else:
    for o in json.loads(root.joinpath("outcomes.json").read_text())["outcomes"]:
        a = agg[o["summary"]]
        a[0] += 1
        for p in o["phase_results"]:
            a[1 if p["phase"] == "Build" else 2] += p["duration"]
print(f"{'outcome':<14}{'n':>4}{'build s':>9}{'test s':>9}")
for k, (n, b, t) in sorted(agg.items(), key=lambda kv: -kv[1][2]):
    print(f"{k:<14}{n:>4}{b:>9.1f}{t:>9.1f}")
