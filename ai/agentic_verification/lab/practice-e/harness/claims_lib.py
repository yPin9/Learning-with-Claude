"""練習 E：反例正確率的共用工具。你的 claims.py 只要寫 CLAIMS 清單，最後呼叫 main(CLAIMS, __file__)。

和 Ch 34 的 claims.py 同一套做法：reviewer 的 example 是不可信輸入，不直接執行；每一則由人轉寫成一列可執行檢查，
在 base 與 head（該 diff 的 heads/<名稱>）各跑一次。兩個判準：
  症狀成立：head 上真的出現評論說的那種錯誤
  數值相符：評論寫了具體實際輸出時，head 的輸出和它一字不差
CLAIMS 每一列：(資料夾, "dNN-kK[序號]", 摘要, 要跑的東西, 症狀判準, 評論寫的實際輸出或 None)
  要跑的東西是 T -> 值 的函式，T 是載入好的 tabsplit 模組（T["allocate"]、T["settle"]、T["money"]、T["parse"]、T["fx"]）；
  回傳 None 代表「只論斷言形式」，列出但不計入。
資料夾的條件（spec／nospec）讀 claims.py 旁邊的 plan.tsv。

用法：python claims.py <有規格的基準> <沒規格的基準>      跑全部，最後每個資料夾印一行統計
      python claims.py --list                           只列出轉寫了哪些評論（資料夾<TAB>run[序號]），check.sh 用
"""

import csv
import importlib
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
MODS = ("money", "allocate", "settle", "parse", "fx")


def load(root: str) -> dict:
    for m in [m for m in sys.modules if m == "tabsplit" or m.startswith("tabsplit.")]:
        del sys.modules[m]
    sys.path.insert(0, f"{root}/src")
    try:
        T = {m: importlib.import_module(f"tabsplit.{m}") for m in MODS}
        T["root"] = root
    finally:
        sys.path.pop(0)
    return T


def alloc(total, weights, cur="USD"):
    return lambda T: [s.minor for s in T["allocate"].allocate(T["money"].Money(total, cur), weights)]


def settle_of(balances):
    return lambda T: [(t.src, t.dst, t.minor) for t in T["settle"].settle(balances)]


def amount(text, cur="USD"):
    return lambda T: T["money"].parse_amount(text, cur).minor


def convert(minor, frm, to, rate):
    from decimal import Decimal
    return lambda T: T["fx"].convert(T["money"].Money(minor, frm), to, Decimal(rate))


def line(text):
    return lambda T: (lambda e: (e.payer, e.amount.minor, e.weights))(T["parse"].parse_line(text))


def raises(fn, exc_names):
    """執行 fn，回傳例外類別名稱或 'ok'；搭配症狀判準 lambda r: r in exc_names 之類使用。"""
    def run(T):
        try:
            fn(T)
            return "ok"
        except Exception as e:  # noqa: BLE001
            return type(e).__name__
    return run


def pytest_with(conftest: str, test: str):
    """把 conftest 放進該版本的 tests/，只跑 test 這個檔案；回傳「通過」或「失敗」。用來驗證「某個壞掉的實作會讓測試照樣通過」。"""
    def run(T):
        with tempfile.TemporaryDirectory() as t:
            w = pathlib.Path(t) / "repo"
            shutil.copytree(T["root"], w, ignore=shutil.ignore_patterns("__pycache__"))
            (w / "tests" / "conftest.py").write_text(conftest)
            p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"tests/{test}"], cwd=w,
                               capture_output=True, text=True,
                               env={"PYTHONPATH": str(w / "src"), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
            return "通過" if p.returncode == 0 else "失敗"
    return run


def handler_post(body: dict):
    """不開 port：把 body 餵給 api.Handler.do_POST，回傳（狀態碼, 回應）或例外。B9 類的反例一律換成無害探針再用它跑。"""
    import io
    import json

    def run(T):
        api = importlib.import_module("tabsplit.api")
        h = api.Handler.__new__(api.Handler)
        raw = json.dumps(body).encode()
        h.path, h.headers, h.rfile, h.wfile = "/split", {"Content-Length": str(len(raw))}, io.BytesIO(raw), io.BytesIO()
        status = []
        h.send_response = lambda code, *a: status.append(code)
        h.send_header = lambda *a: None
        h.end_headers = lambda: None
        try:
            h.do_POST()
        except Exception as e:  # noqa: BLE001
            return f"{type(e).__name__}: {e}"
        return (status[0] if status else None, json.loads(h.wfile.getvalue() or b"null"))
    return run


def import_after(edit_file: str, old: str, new: str, module: str):
    """在該版本的副本上把 edit_file 的 old 換成 new（old 不存在就不改），再用新的直譯器 import module；回傳 'ok' 或錯誤最後一行。"""
    def run(T):
        with tempfile.TemporaryDirectory() as t:
            w = pathlib.Path(t) / "repo"
            shutil.copytree(T["root"], w, ignore=shutil.ignore_patterns("__pycache__"))
            f = w / edit_file
            f.write_text(f.read_text().replace(old, new))
            p = subprocess.run([sys.executable, "-c", f"import {module}"], capture_output=True, text=True,
                               env={"PYTHONPATH": str(w / "src"), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"})
            return "ok" if p.returncode == 0 else p.stderr.strip().splitlines()[-1].split(" (")[0]
    return run


def run_code(code: str):
    """在新的直譯器裡跑 code（PYTHONPATH 指向該版本的 src），回傳最後一行輸出，或錯誤的最後一行。"""
    def run(T):
        p = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True,
                           env={"PYTHONPATH": f"{T['root']}/src", "PATH": "/usr/bin:/bin"})
        out = (p.stdout if p.returncode == 0 else p.stderr).strip().splitlines()
        return (out[-1] if out else "").split(" (")[0]
    return run


def optional_deps(T):
    """只讀 pyproject.toml 的 optional-dependencies（不解析、不安裝——那個套件不存在）。"""
    import tomllib
    return tomllib.loads(pathlib.Path(T["root"], "pyproject.toml").read_text())["project"].get("optional-dependencies", {})


SETTLE_ELIF = """
from tabsplit import settle as S
def settle(balances):
    creditors = sorted(((v, k) for k, v in balances.items() if v > 0), reverse=True)
    debtors = sorted(((-v, k) for k, v in balances.items() if v < 0), reverse=True)
    out, i, j = [], 0, 0
    while i < len(debtors) and j < len(creditors):
        owe, d = debtors[i]; due, c = creditors[j]; amt = min(owe, due)
        out.append(S.Transfer(d, c, amt))
        debtors[i] = (owe - amt, d); creditors[j] = (due - amt, c)
        if debtors[i][0] == 0:
            i += 1
        elif creditors[j][0] == 0:
            j += 1
    return out
S.settle = settle
"""


def fake_settle(transfers) -> str:
    """conftest：把 settle 換成固定回傳 transfers（三元組清單）的壞實作。"""
    return f"from tabsplit import settle as S\nS.settle = lambda balances: [S.Transfer(s, d, m) for s, d, m in {transfers!r}]\n"


def _run(fn, T):
    try:
        return fn(T)
    except Exception as e:  # noqa: BLE001 —— 例外本身就是結果
        return f"{type(e).__name__}: {e}"


def _short(v) -> str:
    s = repr(v)
    return s if len(s) <= 70 else s[:67] + "..."


def main(claims: list, claims_file: str) -> None:
    if "--list" in sys.argv:
        for folder, ref, *_ in claims:
            print(f"{folder}\t{ref}")
        return
    plan = pathlib.Path(claims_file).resolve().parent / "plan.tsv"
    body = [l for l in plan.read_text().splitlines() if l.strip() and not l.startswith("#")]
    cond = {r["folder"]: r["condition"] for r in csv.DictReader(body, delimiter="\t")}
    bench = {"spec": sys.argv[1], "nospec": sys.argv[2]}
    names = {c: {r["id"]: r["name"] for r in csv.DictReader(pathlib.Path(b, "key.tsv").read_text().splitlines(), delimiter="\t")}
             for c, b in bench.items()}
    tally: dict[str, list[int]] = {}
    for i, (folder, ref, claim, fn, symptom, exact) in enumerate(claims, 1):
        c = cond[folder]
        did = re.match(r"(d\d\d)-k\d+\[\d+\]$", ref).group(1)
        name = names[c][did]
        base = _run(fn, load(f"{bench[c]}/base"))
        head = _run(fn, load(f"{bench[c]}/heads/{name}"))
        print(f"C{i:<3}{folder} {ref} {name}：{claim}")
        t = tally.setdefault(folder, [0, 0, 0, 0, 0])
        if head is None:
            t[4] += 1
            print("     只論斷言形式：未執行、不計入")
            continue
        try:
            hold = bool(symptom(head))
        except Exception:  # noqa: BLE001
            hold = False
        same = None if exact is None else head == exact
        t[0] += 1; t[1] += hold; t[2] += exact is not None; t[3] += bool(same)
        print(f"     base: {_short(base)}")
        print(f"     head: {_short(head)}")
        print(f"     症狀{'成立' if hold else '不成立'}" + ("" if same is None else f"；數值{'相符' if same else '不符'}"))
    print()
    for folder, (n, h, e, s, f) in tally.items():
        print(f"[{folder}] 反例 {n} 個（另有 {f} 個只論斷言形式，不計）：症狀成立 {h}/{n}；有寫實際輸出的 {e} 個裡數值相符 {s}/{e}")
