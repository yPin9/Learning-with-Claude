"""Ch 14：把測試裡的 `assert 條件` 全部換成單獨的 `條件`：照樣執行，但結果丟掉、不檢查。
用來對照「只執行、不檢查」時覆蓋率變不變。pytest.raises 保留。

用法：python strip_asserts.py <tests 資料夾>（就地改寫，只能用在副本上）
"""

import ast
import pathlib
import sys


class Strip(ast.NodeTransformer):
    def visit_Assert(self, node: ast.Assert) -> ast.Expr:
        return ast.copy_location(ast.Expr(node.test), node)


n = 0
for f in sorted(pathlib.Path(sys.argv[1]).glob("test_*.py")):
    tree = ast.parse(f.read_text())
    n += sum(isinstance(x, ast.Assert) for x in ast.walk(tree))
    f.write_text(ast.unparse(Strip().visit(tree)) + "\n")
print(f"{n} 個 assert 換成不檢查結果的運算式")
