"""比較兩次 mutmut 執行的逐 mutant 狀態：python diff_status.py <專案A> <專案B> [pattern]"""

import fnmatch
import json
import sys
from pathlib import Path

from mutmut.stats import status_by_exit_code


def load(root: str) -> dict[str, str]:
    out = {}
    for meta in Path(root, "mutants").rglob("*.py.meta"):
        for k, v in json.loads(meta.read_text())["exit_code_by_key"].items():
            out[k] = status_by_exit_code[v]
    return out


a, b = load(sys.argv[1]), load(sys.argv[2])
pat = sys.argv[3] if len(sys.argv) > 3 else "*"
keys = sorted(k for k in a.keys() & b.keys() if fnmatch.fnmatch(k, pat))
changed = [(k, a[k], b[k]) for k in keys if a[k] != b[k]]
print(f"{len(keys)} mutants compared, {len(changed)} changed status")
for k, x, y in changed:
    print(f"  {k.rsplit('.', 1)[1]}: {x} -> {y}")
