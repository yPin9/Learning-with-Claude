"""在原碼與某個 mutant 上各跑一次 settle，印出轉帳清單（含 0 元轉帳）。

用法：python show_mutant.py <跑過 mutmut 的專案> <mutant 名稱> '<balances 的 JSON>'
mutant 用 mut.py 的單行替換套進暫存副本，再用子行程 import，避免兩份 tabsplit 互相遮蔽。
"""

import json
import subprocess
import sys
import tempfile
from pathlib import Path

from mut import copy_with, mutation

proj, name, balances = Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])
SNIPPET = ("import json, sys; sys.path.insert(0, 'src'); from tabsplit.settle import settle; "
           "print([(t.src, t.dst, t.minor) for t in settle(json.loads(sys.argv[1]))])")
print("input   ", balances)
with tempfile.TemporaryDirectory() as tmp:
    for label, mut in (("original", None), (name.rsplit(".", 1)[1], mutation(proj, name))):
        work = copy_with(proj, Path(tmp) / label, mut)
        out = subprocess.run([sys.executable, "-c", SNIPPET, json.dumps(balances)], cwd=work,
                             capture_output=True, text=True, timeout=5).stdout.strip()
        print(f"{label:<8}", out)
