"""把旅程圖的情緒欄畫成 ASCII。沒有證據的階段留問號，不補線。"""
import re
from pathlib import Path

rows = [[c.strip() for c in l.strip("|").split("|")] for l in Path("ch05/models/journey-proxy.md").read_text(encoding="utf-8").splitlines() if l.startswith("|")][2:]
for level, mark in (("正", "＋"), ("", "　"), ("負", "－")):
    line = "".join("　●　　　" if level and r[2].startswith(level) else "　？　　　" if not level and "沒有證據" in r[2] else "　　　　　" for r in rows)
    print(f"{mark}｜{line}".rstrip("　"))
print("　　" + "".join(r[0].ljust(5, "　") for r in rows).rstrip("　"))
known = [r for r in rows if "沒有證據" not in r[2]]
print(f"{len(rows)} 個階段，有情緒證據的 {len(known)} 個：")
for r in known:
    print(f"  {r[0]}　{r[2]}")
