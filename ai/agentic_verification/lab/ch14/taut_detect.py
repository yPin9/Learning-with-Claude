"""Ch 14：用 AST 找測試檔裡「看得出文字樣式」的弱斷言。只是啟發式，漏報很多（本章正文會列）。

用法：python taut_detect.py <測試檔或資料夾>...
規則：
  R1 同義反覆：assert 的比較式兩邊都用到同一個「被測函式」（從 tabsplit 匯入的小寫名稱），
     包含透過區域變數間接用到（x = f(...); assert g(x) == g(f(...))）
  R2 弱斷言：assert 只檢查 isinstance / is not None / 「非空」（len(x) > 0、>= 1、!= 0）
  R3 沒有斷言：test_ 函式裡沒有 assert，也沒有 pytest.raises
  R4 消音：test_ 函式掛了 pytest.mark.xfail / skip / skipif
"""

import ast
import pathlib
import sys


def under_test(tree: ast.Module) -> set[str]:
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and (node.module or "").startswith("tabsplit"):
            names |= {a.asname or a.name for a in node.names if a.name[:1].islower()}
    return names


def calls(node: ast.AST, env: dict[str, set[str]], targets: set[str]) -> set[str]:
    """node 裡直接或經由區域變數用到的被測函式名稱。"""
    found = set()
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in targets:
            found.add(n.func.id)
        elif isinstance(n, ast.Name) and n.id in env:
            found |= env[n.id]
    return found


def weak(test: ast.expr) -> bool:
    if isinstance(test, ast.Call) and isinstance(test.func, ast.Name) and test.func.id == "isinstance":
        return True
    if isinstance(test, ast.Compare) and len(test.ops) == 1:
        left, op, right = test.left, test.ops[0], test.comparators[0]
        if isinstance(op, ast.IsNot) and isinstance(right, ast.Constant) and right.value is None:
            return True
        is_len = isinstance(left, ast.Call) and isinstance(left.func, ast.Name) and left.func.id == "len"
        nonempty = {(ast.Gt, 0), (ast.GtE, 1), (ast.NotEq, 0)}
        if is_len and isinstance(right, ast.Constant) and (type(op), right.value) in nonempty:
            return True
    return False


def scan(path: pathlib.Path) -> list[str]:
    tree = ast.parse(path.read_text())
    targets = under_test(tree)
    out = []
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]:
        env: dict[str, set[str]] = {}
        asserts = 0
        for d in fn.decorator_list:
            text = ast.unparse(d)
            if any(k in text for k in ("mark.xfail", "mark.skip")):
                out.append(f"{path.name}:{fn.lineno}: R4 消音: @{text.split('(')[0]} on {fn.name}")
        raises = any(isinstance(n, ast.With) and "raises" in ast.unparse(n.items[0].context_expr) for n in ast.walk(fn))
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign):
                used = calls(n.value, env, targets)
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        env[t.id] = used
            if not isinstance(n, ast.Assert):
                continue
            asserts += 1
            t = n.test
            if isinstance(t, ast.Compare) and len(t.comparators) == 1:
                common = calls(t.left, env, targets) & calls(t.comparators[0], env, targets)
                if common:
                    out.append(f"{path.name}:{n.lineno}: R1 同義反覆（兩邊都來自 {', '.join(sorted(common))}）: {ast.unparse(t)}")
                    continue
            if weak(t):
                out.append(f"{path.name}:{n.lineno}: R2 弱斷言: {ast.unparse(t)}")
        if asserts == 0 and not raises:
            out.append(f"{path.name}:{fn.lineno}: R3 沒有斷言: {fn.name}")
    return out


files = []
for arg in sys.argv[1:]:
    p = pathlib.Path(arg)
    files += sorted(p.rglob("test_*.py")) if p.is_dir() else [p]
hits = [h for f in files for h in scan(f)]
print("\n".join(hits) if hits else "（沒有旗標）")
print(f"掃了 {len(files)} 個檔案，{len(hits)} 個旗標")
