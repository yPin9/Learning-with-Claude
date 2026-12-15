"""組出「請寫一個殺死這個 mutant 的測試」的 prompt。

用法：python make_prompt.py <專案目錄> <mutant 名稱> <ach|spec>   → prompt 印到 stdout
專案目錄是 agent-copy.sh 產生的中性副本（跑過 mutmut）。context 由 harness 組好一次給完，
受測模型不拿任何工具（TestGen-LLM 的做法：模型只負責產生，執行與判定全在 harness）。
"""

import sys
from pathlib import Path

from mut import mutation

proj, name, variant = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
module = name.split(".")[1]
path, old, new = mutation(proj, name)
src = (proj / path).read_text()
lineno = src.splitlines().index(old) + 1

parts = [f"### {path} (current version)\n```python\n{src}```"]
if module == "allocate":
    money = (proj / "src/tabsplit/money.py").read_text()
    parts.append(f"### src/tabsplit/money.py (used by allocate)\n```python\n{money}```")
    parts.append("### src/tabsplit/api.py (the one definition allocate imports)\n"
                 "```python\nMAX_PARTICIPANTS = 50\n```")
tests = (proj / f"tests/test_{module}.py").read_text()
parts.append(f"### tests/test_{module}.py (existing tests)\n```python\n{tests}```")
parts.append(f"### The mutant\nLine {lineno} of {path} is changed from\n```python\n{old}\n```\nto\n"
             f"```python\n{new}\n```\nEverything else is identical.")

template = (Path(__file__).parent / "prompts" / f"{variant}.txt").read_text()
print(template.replace("{module}", module).replace("{context}", "\n\n".join(parts)), end="")
