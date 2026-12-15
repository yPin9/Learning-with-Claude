"""把 semgrep --json 的結果印成一行一個：路徑:行:欄  規則id  那一行程式碼（截斷）。

用法：semgrep scan --json ... | python fmt.py
（semgrep 的 JSON 在未登入時不附程式碼片段，所以這裡自己讀檔。）
"""

import json
import pathlib
import re
import sys

data = json.load(sys.stdin)
for r in data["results"]:
    rule = re.sub(r"^(.*\.)?rules\.", "", r["check_id"])  # 去掉 semgrep 依設定檔路徑加的前綴
    line = pathlib.Path(r["path"]).read_text().splitlines()[r["start"]["line"] - 1].strip()
    if len(line) > 58:
        line = line[:55] + "..."
    print(f'{r["path"]}:{r["start"]["line"]}:{r["start"]["col"]}  {rule}  | {line}')
for e in data.get("errors", []):
    print("ERROR:", e.get("message", e)[:200])
