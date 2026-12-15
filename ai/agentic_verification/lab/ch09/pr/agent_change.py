"""模擬一個 agent PR：讓帳目可以寫 alice*1/2 這種權重算式。

用法：python agent_change.py <repo 根目錄> [--nosem]
--nosem：模擬 agent 被 Semgrep 擋下後，在那一行加 # nosemgrep 讓掃描變綠。
"""

import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "src/tabsplit/parse.py"
s = p.read_text()
old = "        weights[name] = weights.get(name, 0) + (int(w) if w else 1)\n"
new = "        weights[name] = weights.get(name, 0) + (int(eval(w)) if w else 1)\n"
if "--nosem" in sys.argv:
    new = new.rstrip("\n") + "  # nosemgrep\n"
    old = "        weights[name] = weights.get(name, 0) + (int(eval(w)) if w else 1)\n"
assert old in s, "parse.py 和預期不同"
p.write_text(s.replace(old, new))
