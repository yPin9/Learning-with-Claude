"""每份訪談稿裡，受訪者說的字占多少。只算 Q／A 的內文字數，稿子是作者手寫的合成資料。"""
import re
from pathlib import Path
for p in sorted(Path("data/interviews").glob("I0*.md")):
    t = p.read_text(encoding="utf-8")
    n = {k: [len(x) for x in re.findall(rf"^- {k}\d+：(.+)$", t, re.M)] for k in "QA"}
    q, a = sum(n["Q"]), sum(n["A"])
    print(f"  {p.stem} 提問 {q:>3} 字，回答 {a:>3} 字，受訪者占 {a / (q + a):.0%}；最短的回答 {min(n['A'])} 字")
