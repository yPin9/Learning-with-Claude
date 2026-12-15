"""Ch 44：從凍結的 lab/tabsplit 複製出要上線比較的幾個版本（只改副本，不碰原版）。

  v1   原版副本（B1、B9 都在）——「線上正在跑的舊版」
  v2   修 B1（Ch 16 fixes.py 的最大餘數法）＋ 修 B9（用 ast 白名單取代 eval）
  v2b  v2 再修一個 shadow 找到的回歸：權重字串前面有空白時 ast.parse 會丟 IndentationError
  v3   v2b，但 allocate 被「重寫」成 float + int() 截斷版的最大餘數法（刻意引入的回歸）
  v4   v2b，每個請求多 20 ms（模擬新版多打一次下游服務；刻意引入的效能回歸）

每個修改都是錨定字串替換；錨點找不到就中止（代表 tabsplit 被改過）。
用法：python versions.py <tabsplit 原版> <輸出目錄>
"""

import pathlib
import shutil
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "ch16"))
from fixes import ALLOC_NEW, ALLOC_OLD  # noqa: E402  B1 修法沿用 Ch 16（它的精度邊界在 B2/B3，不在 B1）

EVAL_OLD = '        weights = [int(eval(body["weights"][n])) for n in names]\n'
EVAL_NEW = '        weights = [int(safe_arith(body["weights"][n])) for n in names]\n'
SAFE_ARITH = '''import ast
import operator

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv}


def safe_arith(text: str) -> float:
    """只允許數字常數與 + - * /（取代 eval，修 B9）。"""

    def ev(node: ast.AST) -> float:
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
            return _OPS[type(node.op)](ev(node.left), ev(node.right))
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return -ev(node.operand)
        raise ValueError(f"unsupported weight expression: {text!r}")

    return ev(ast.parse(text, mode="eval").body)


'''
STRIP_OLD = 'ast.parse(text, mode="eval")'
STRIP_NEW = 'ast.parse(text.strip(), mode="eval")'

# v3：看起來是同一個演算法（最大餘數法），只是用 float 算精確份額、用 int() 取整。
# int() 向零截斷：金額為負時零頭 remainder 變成負數，order[:remainder] 就變成「除了最後幾個人都 +1」。
ALLOC_V3 = """    exact = [total.minor * w / wsum for w in weights]
    shares = [int(x) for x in exact]
    remainder = total.minor - sum(shares)
    # 零頭給小數部分最大的人（最大餘數法）
    order = sorted(range(len(weights)), key=lambda i: -(exact[i] - shares[i]))
    for i in order[:remainder]:
        shares[i] += 1
"""
ALLOC_V3_OLD = "    # 先按比例無條件捨去，剩下的零頭再分配\n    shares = [total.minor * w // wsum for w in weights]\n    remainder = total.minor - sum(shares)\n" + ALLOC_NEW

SLOW_OLD = "    def do_POST(self) -> None:\n"
SLOW_NEW = "    def do_POST(self) -> None:\n        time.sleep(0.02)  # 模擬：新版每個請求多一次下游呼叫\n"


def patch(path: pathlib.Path, old: str, new: str) -> None:
    text = path.read_text()
    if text.count(old) != 1:
        sys.exit(f"versions.py: 錨點在 {path.name} 出現 {text.count(old)} 次（應為 1）：{old[:40]!r}")
    path.write_text(text.replace(old, new))


def build(src: pathlib.Path, out: pathlib.Path) -> None:
    if out.exists():
        shutil.rmtree(out)
    ign = shutil.ignore_patterns("__pycache__", ".pytest_cache", ".ruff_cache", ".hypothesis")
    for v in ("v1", "v2", "v2b", "v3", "v4"):
        shutil.copytree(src, out / v, ignore=ign)
    for v in ("v2", "v2b", "v3", "v4"):
        pkg = out / v / "src" / "tabsplit"
        patch(pkg / "allocate.py", ALLOC_OLD, ALLOC_NEW)
        patch(pkg / "api.py", EVAL_OLD, EVAL_NEW)
        patch(pkg / "api.py", "\n\nclass Handler", "\n\n" + SAFE_ARITH + "class Handler")
        if v != "v2":
            patch(pkg / "api.py", STRIP_OLD, STRIP_NEW)
    patch(out / "v3" / "src" / "tabsplit" / "allocate.py", ALLOC_V3_OLD, ALLOC_V3)
    v4 = out / "v4" / "src" / "tabsplit" / "api.py"
    patch(v4, SLOW_OLD, SLOW_NEW)
    patch(v4, "import json\n", "import json\nimport time\n")
    print("built:", " ".join(sorted(p.name for p in out.iterdir())))


if __name__ == "__main__":
    build(pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]))
