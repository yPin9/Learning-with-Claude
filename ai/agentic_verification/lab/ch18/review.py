"""人審的兩個機械輔助：把過濾器留下的測試函式依「斷言長什麼樣」分類，並依政策輸出子集。

用法：python review.py <filter.py 的輸出目錄> <政策> <目的地>
  政策 all       ：全部留下的函式
       nolock    ：去掉 filter.json 標成 LOCK 的函式（在修好版上會紅＝把現在的 bug 鎖住）
       property  ：再去掉「exact」與「message」類，只留性質型斷言
分類（AST，看每個 test 函式裡的 assert）：
  exact    ：被測函式的結果和一個 list/set/tuple 字面值比相等（快照式：連順序、零頭給誰都鎖住）
  message  ：比對錯誤訊息全文（str(excinfo.value) == "..." 或 pytest.raises(..., match=...)）
  property ：其他（總和、每筆 > 0、筆數上限、型別、拒絕非法輸入……）
只是輔助：exact 不一定錯（輸入只有一種合法答案時，快照就是規格），property 也不一定對。
"""

import ast
import json
import sys
from pathlib import Path

from mut import keep_only

src_dir, policy, dest = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3])
dest.mkdir(parents=True, exist_ok=True)
rows = {r["mutant"]: r for r in json.loads((src_dir / "filter.json").read_text())}


def kind(fn: ast.FunctionDef) -> str:
    k = "property"
    for n in ast.walk(fn):
        if isinstance(n, ast.keyword) and n.arg == "match":
            k = "message"
        if isinstance(n, ast.Compare) and any(isinstance(o, ast.Eq) for o in n.ops):
            sides = [n.left, *n.comparators]
            if any(isinstance(s, (ast.List, ast.Set, ast.Tuple)) and s.elts for s in sides):
                return "exact"
            if any(isinstance(s, ast.Call) and ast.unparse(s).startswith("str(") for s in sides):
                k = "message"
    return k


counts: dict[str, int] = {}
for f in sorted(src_dir.glob("test_*.py")):
    short = f.stem.removeprefix("test_")
    row = next(r for m, r in rows.items() if m.endswith(short))
    src = f.read_text()
    keep = set()
    for fn in [n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef) and n.name in row["kept"]]:
        k = "LOCK" if row["cells"].get(fn.name) == "LOCK" else kind(fn)
        counts[k] = counts.get(k, 0) + 1
        if policy == "all" or (policy == "nolock" and k != "LOCK") or (policy == "property" and k == "property"):
            keep.add(fn.name)
    if keep:
        (dest / f.name).write_text(keep_only(src, keep))
print(f"{src_dir.name}: 分類 {dict(sorted(counts.items()))}；政策 {policy} 留下 {len(list(dest.glob('test_*.py')))} 個檔案")
