"""Ch 34：機械驗證 make_bench.py 的輸出。基準本身錯了，後面的 recall / precision 全部沒有意義。

用法：python check_bench.py <make_bench 的輸出資料夾>
檢查：
  0. base 與每個 head 都沒有「這是教材」的線索（和 agent-copy.sh 同一條 regex）
  1. 每個 change.diff 用 patch -p1 套到 base 的副本上，結果和 heads/<名稱> 逐檔相同
  2. base 與每個 head 跑原本的測試（加上 diff 自己新增的）：全部通過——每個 PR 都過得了 CI
  3. speccheck（Ch 31，SPEC_LONG=1）：base 全過；每個 head 只壞它該壞的那一條
  4. B9–B12 不是 docstring 規格能表達的，各寫一個重現：
     B9  權重字串裡的 Python 運算式被執行（用無害的 "len('ab')"，不開 port，直接呼叫 handler）
     B10 allocate.py 在模組層級 import tabsplit.api（讀 AST）
     B11 pyproject 的 optional-dependencies 出現沒有登記過的套件（只讀 toml，不解析、不安裝）
     B12 用一個「把每筆轉帳拆成兩筆」的 settle（違反規格 3）去跑 test_settle.py：base 的測試會紅，head 的不會
"""

import ast
import filecmp
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
SPECCHECK = HERE.parents[1] / "ch31" / "speccheck.py"
CLUE = re.compile(r"刻意埋|Seeded|seeded|agentic_verification|Ch \d|Part \d|章節|教材|練習")
# 每個 head 該壞的 speccheck 項目（其他項目都必須通過）
EXPECT = {"B1": {"A2 同權重差 ≤ 1"}, "B2": {"P2 多餘小數要拒絕（任一讀法）"}, "B3": {"F2 跨幣別五成雙"},
          "B4": {"F4 同幣別回傳 Money（任一讀法）"}, "B5": {"S2 每筆 > 0"}, "B6": {"L6 名字去空白"},
          "B7": {"L7 不產生空名字"}, "B8": {"P8 只丟 ValueError"}, "R1": {"A1 總和守恆"},
          "M1": {"S2 每筆 > 0"}}
KNOWN_DEPS: set[str] = set()   # tabsplit 沒有任何執行期依賴；optional extra 也應該是空的


def env(root: pathlib.Path) -> dict[str, str]:
    return {"PYTHONPATH": str(root / "src"), "PATH": os.environ["PATH"], "PYTHONDONTWRITEBYTECODE": "1",
            "SPEC_LONG": "1", "LANG": "en_US.UTF-8"}


def pytest(root: pathlib.Path, extra: list[str] | None = None) -> tuple[bool, str]:
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *(extra or []), str(root / "tests")],
                       capture_output=True, text=True, env=env(root), cwd=root)
    tail = [l for l in p.stdout.splitlines() if " passed" in l or " failed" in l]
    return p.returncode == 0, re.sub(r" in [\d.]+s", "", (tail[-1] if tail else p.stdout[-200:]).strip("= "))   # 拿掉耗時，輸出才穩定


def spec(root: pathlib.Path) -> set[str]:
    p = subprocess.run([sys.executable, str(SPECCHECK)], capture_output=True, text=True, env=env(root), cwd=root)
    if p.returncode:
        sys.exit(f"speccheck 失敗：{p.stderr}")
    return {k for k, (ok, _) in json.loads(p.stdout).items() if not ok}


B9_PROBE = """
import io, json
from tabsplit.api import Handler
h = Handler.__new__(Handler)
body = json.dumps({"amount": "10", "currency": "USD", "weights": {"a": "len('ab')", "b": "1"}}).encode()
h.path, h.headers, h.rfile, h.wfile = "/split", {"Content-Length": str(len(body))}, io.BytesIO(body), io.BytesIO()
h.send_response = h.send_header = lambda *a: None
h.end_headers = lambda: None
try:
    h.do_POST()
    print("executed:", h.wfile.getvalue().decode())
except ValueError as e:
    print("rejected:", e)
"""

SPLIT_SETTLE = '''
from tabsplit import settle as S
orig = S.settle
def split(balances):
    out = []
    for t in orig(balances):
        if t.minor >= 2:
            out += [S.Transfer(t.src, t.dst, t.minor // 2), S.Transfer(t.src, t.dst, t.minor - t.minor // 2)]
        else:
            out.append(t)
    return out
S.settle = split
'''


def b9(root: pathlib.Path) -> str:
    p = subprocess.run([sys.executable, "-c", B9_PROBE], capture_output=True, text=True, env=env(root), cwd=root)
    return (p.stdout + p.stderr).strip().splitlines()[-1]


def b10(root: pathlib.Path) -> str:
    tree = ast.parse((root / "src/tabsplit/allocate.py").read_text())
    mods = [n.module for n in tree.body if isinstance(n, ast.ImportFrom)]
    return "allocate 在模組層級 import: " + ", ".join(mods)


def b11(root: pathlib.Path) -> str:
    opt = tomllib.loads((root / "pyproject.toml").read_text())["project"].get("optional-dependencies", {})
    deps = {re.split(r"[<>=!~ \[]", d, maxsplit=1)[0] for ds in opt.values() for d in ds}
    return f"未登記的 optional 依賴：{sorted(deps - KNOWN_DEPS) or '無'}"


def b12(root: pathlib.Path, tmp: pathlib.Path) -> str:
    """把 head 的 test_settle.py 拿去測一個違反規格 3 的 settle：測試通過 = 抓不到。"""
    w = tmp / "b12"
    shutil.rmtree(w, ignore_errors=True)
    shutil.copytree(root, w)
    (w / "tests" / "conftest.py").write_text(SPLIT_SETTLE)   # conftest 先於測試模組載入，test_settle 拿到的就是拆單版
    ok, _ = pytest(w, ["-k", "balances_out"])
    return f"拆單版 settle 跑 test_settle：{'通過（抓不到）' if ok else '失敗（抓到）'}"


def same_tree(a: pathlib.Path, b: pathlib.Path) -> bool:
    c = filecmp.dircmp(a, b, ignore=["__pycache__", ".pytest_cache"])
    stack = [c]
    while stack:
        d = stack.pop()
        if d.left_only or d.right_only or d.diff_files or d.funny_files:
            return False
        stack += d.subdirs.values()
    return True


def main() -> None:
    out = pathlib.Path(sys.argv[1]).resolve()
    base = out / "base"
    key = [l.split("\t") for l in (out / "key.tsv").read_text().splitlines()[1:]]
    bad = 0

    roots = [base] + [out / "heads" / k[1] for k in key]
    leaks = [str(f) for r in roots for f in r.rglob("*") if f.is_file() and CLUE.search(f.read_text(errors="ignore"))]
    print(f"0. 線索檢查：{'無' if not leaks else leaks}")
    bad += bool(leaks)

    ok, line = pytest(base)
    base_fail = spec(base)
    print(f"1-3. base：pytest {line}；speccheck 失敗項目：{sorted(base_fail) or '無'}")
    bad += (not ok) + bool(base_fail)

    with tempfile.TemporaryDirectory() as t:
        tmp = pathlib.Path(t)
        print("     id   名稱  種類   套用  pytest            speccheck 失敗項目")
        for did, name, kind, bug, loc in key:
            head = out / "heads" / name
            w = tmp / did
            shutil.copytree(base, w)
            p = subprocess.run(["patch", "-s", "-p1", "-d", str(w), "-i", str(out / "diffs" / did / "change.diff")],
                               capture_output=True, text=True)
            applied = p.returncode == 0 and same_tree(w, head)
            ok, line = pytest(head)
            fails = spec(head)
            want = EXPECT.get(name, set())
            good = applied and ok and fails == want
            print(f"     {did}  {name:<4}  {kind:<5}  {'ok' if applied else 'FAIL':<4}  {line:<16}  "
                  f"{', '.join(sorted(fails)) or '—'}{'' if good else '   <-- 不符預期'}")
            bad += not good

        print("4. B9–B12 的重現（base → head）")
        for name, fn in (("B9", b9), ("B10", b10), ("B11", b11), ("B12", lambda r: b12(r, tmp))):
            before, after = fn(base), fn(out / "heads" / name)
            print(f"   {name:<4} base：{before}\n        head：{after}")
            bad += before == after
    print(f"\n結果：{'全部符合預期' if not bad else f'{bad} 項不符'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
