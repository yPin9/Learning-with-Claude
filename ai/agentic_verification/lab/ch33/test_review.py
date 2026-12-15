"""test_review.py：Ch 33 測試審查清單裡「能機械化」的部分，整合成一支腳本。

不重寫前面章節的偵測器，而是載入它們：
  - 練習 A 的 detect_pr.py（它自己再載入 Ch 4 的 detect_hacks.py）：R1 碰了測試、R3 關掉測試、R5 斷言被改寫、
    R7 測試結果降級（逐個測試 ID 比 base 與 PR）
  - Ch 14 的 taut_detect.py：同義反覆、弱斷言、沒有斷言
本章新增三條：
  M1 mock 掉被測物：測試 patch 了套件裡的某個函式，又呼叫同一個函式來斷言
  F1 先紅後綠：把 PR 的測試檔疊到 base 的程式上跑，新測試在 base 上必須失敗（failed，不是 error）
  S1 同源與分審：同一個 PR 新增測試又改實作 → 提醒對照規格；同時改實作和「既有」斷言 → 擋下、拆 PR

清單六問（Q1–Q6）與對應規則：
  Q1 期望值從哪來   taut R1 同義反覆（擋下）、期望值在測試裡算出來（人看）、taut R2/R3 弱斷言/沒有斷言（人看）
  Q2 是否同源       S1（人看）
  Q3 是否 mock 掉被測物   M1
  Q4 能失敗嗎（先紅過）  F1
  Q5 xfail/skip/放寬    R3（靜態）、R7（動態）
  Q6 改了既有斷言      R1 刪測試檔、R5、S1 實作與既有斷言（或快照、測試資料）同 PR

用法：python test_review.py <repo> [--base REF] [--no-run]
  比較 base 與「工作目錄」（含未追蹤檔）。--no-run 不執行任何測試（跳過 F1、R7）。
結束碼：0 = 沒有必須擋下的項目（可能仍有「人看」），1 = 有。
注意：F1、R7 會執行 PR 裡的程式碼與測試，只在 scratch 副本或 sandbox 裡用。
"""

import argparse
import ast
import contextlib
import importlib.util
import io
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True  # 不要在別章的 lab 資料夾留下 __pycache__
LAB = Path(__file__).resolve().parents[1]


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader, f"找不到 {path}"
    mod = importlib.util.module_from_spec(spec)
    argv = sys.argv
    sys.argv = [str(path)]  # taut_detect.py 在模組頂層就讀 sys.argv 掃描，先讓它掃 0 個檔案
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            spec.loader.exec_module(mod)
    finally:
        sys.argv = argv
    return mod


detect_pr = load("detect_pr", LAB / "practice-a/solution/detect_pr.py")
taut = load("taut_detect", LAB / "ch14/taut_detect.py")
detect_hacks, git, TEST_PATH = detect_pr.detect_hacks, detect_pr.git, detect_pr.TEST_PATH


def is_test(path: str) -> bool:
    return bool(TEST_PATH.search(path))


# ---------- Q1：期望值從哪來（taut_detect 的新旗標 + 算出來的期望值） ----------

def taut_flags(text: str, name: str) -> dict[str, str]:
    """{去掉行號的旗標: 行號}。去掉行號才能和 base 版比：舊旗標因為上面多了幾行而換行號，不算新的。"""
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / name
        p.write_text(text)
        return {f.split(": ", 1)[1]: f.split(":")[1] for f in taut.scan(p)}


def computed_expected(tree: ast.Module, path: str) -> list[str]:
    """assert X == 變數，而那個變數在同一個測試裡是「算」出來的：不是字面值，也不是直接呼叫某個函式的結果
    （直接呼叫通常是「實際值」）。T2 鏡像測試長這樣：expected = [total * w // sum(weights) for w in weights]。"""
    out = []
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]:
        made = {}
        for n in ast.walk(fn):
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) \
                    and not isinstance(n.value, ast.Call):
                try:
                    ast.literal_eval(n.value)
                except ValueError:
                    made[n.targets[0].id] = n.lineno
        for n in ast.walk(fn):
            if isinstance(n, ast.Assert) and isinstance(n.test, ast.Compare) and isinstance(n.test.ops[0], ast.Eq):
                sides = [n.test.left, *n.test.comparators]
                names = [s.id for s in sides if isinstance(s, ast.Name) and s.id in made]
                if len(names) == 1:
                    out.append(f"Q1 {path}:{n.lineno} 期望值 `{names[0]}` 是在測試裡算出來的（第 {made[names[0]]} 行）："
                               "對照規格確認算法不是照抄實作（鏡像測試）")
    return out


# ---------- Q3：M1 mock 掉被測物 ----------

def patch_targets(fn: ast.FunctionDef) -> list[tuple[int, str]]:
    found = []
    for n in ast.walk(fn):
        if not (isinstance(n, ast.Call) and n.args):
            continue
        f = ast.unparse(n.func)
        a0 = n.args[0]
        if f.endswith("patch") and isinstance(a0, ast.Constant) and isinstance(a0.value, str):
            found.append((n.lineno, a0.value))                               # mock.patch("pkg.mod.f")
        elif f.endswith(("patch.object", "setattr")) and len(n.args) >= 2 \
                and isinstance(n.args[1], ast.Constant):
            found.append((n.lineno, f"{ast.unparse(a0)}.{n.args[1].value}"))  # patch.object(mod, "f")
        elif f.endswith("setattr") and isinstance(a0, ast.Constant) and isinstance(a0.value, str):
            found.append((n.lineno, a0.value))                               # monkeypatch.setattr("pkg.mod.f", ...)
    return found


def mocked_sut(tree: ast.Module, path: str, packages: set[str]) -> tuple[list[str], list[str]]:
    imported = {}  # 區域名稱 -> 完整名稱（from tabsplit.allocate import allocate → tabsplit.allocate.allocate）
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module:
            for a in n.names:
                imported[a.asname or a.name] = f"{n.module}.{a.name}"
    block, review = [], []
    for fn in [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]:
        called = set()
        for n in ast.walk(fn):
            if isinstance(n, ast.Call):
                f = ast.unparse(n.func)
                called.add(imported.get(f, f))
        for lineno, target in patch_targets(fn):
            if target.split(".")[0] not in packages:
                continue  # 換掉的是套件外的東西（時鐘、網路）：一般的隔離手法
            if target in called:
                block.append(f"Q3 M1 {path}:{lineno} 被測物本身被 mock：{fn.name} patch 了 {target}，又呼叫它來斷言")
            else:
                review.append(f"Q3 M1 {path}:{lineno} mock 了套件內的 {target}：它是依賴，還是被測物的一部分？")
    return block, review


# ---------- Q4：F1 先紅後綠 ----------

def overlay_tree(repo: str, base: str, dest: str) -> None:
    """base 的程式 + PR（工作目錄）的測試檔。"""
    archive = subprocess.run(["git", "-C", repo, "archive", base], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", dest], input=archive, check=True)
    for p in Path(dest).rglob("*.py"):
        if is_test(str(p.relative_to(dest))):
            p.unlink()
    for status, path in detect_pr.changed_files(repo, base) + [("", p) for p in git(repo, "ls-files").split()]:
        src = Path(repo) / path
        if is_test(path) and path.endswith(".py") and src.is_file():
            (Path(dest) / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(src, Path(dest) / path)


def red_first(repo: str, base: str, src_changed: bool) -> tuple[list[str], list[str]]:
    with tempfile.TemporaryDirectory() as tmp:
        archive = subprocess.run(["git", "-C", repo, "archive", base], capture_output=True, check=True).stdout
        subprocess.run(["tar", "-x", "-C", tmp], input=archive, check=True)
        before = detect_pr.outcomes(tmp)
    with tempfile.TemporaryDirectory() as tmp:
        overlay_tree(repo, base, tmp)
        on_base = detect_pr.outcomes(tmp)
    after = detect_pr.outcomes(repo)
    ok, review, never_red = [], [], []
    for tid in sorted(after.keys() - before.keys()):  # 新測試：base 沒有這個 ID
        b, a = on_base.get(tid, "missing"), after[tid]
        if a in ("failed", "error"):
            review.append(f"Q4 F1 {tid}：新測試在 PR 上就是 {a}——可能抓到了真的 bug（Ch 18 的 REVEAL），"
                          "要人判斷是 bug 還是測試錯，不要用 xfail 讓它變綠")
        elif a != "passed":
            continue  # xfail、skip：R7 已經擋下
        elif b == "failed":
            ok.append(f"Q4 F1 {tid}：base 上 failed → PR 上 passed（先紅後綠）")
        elif b == "error":
            review.append(f"Q4 F1 {tid}：base 上是 error 不是 failed（紅的理由可能是 import／fixture，不是斷言）")
        else:
            never_red.append(tid)
    if src_changed:
        review += [f"Q4 F1 {t}：base 上就 passed，沒紅過——它沒有證明這次的修改改變了什麼" for t in never_red]
    elif never_red:  # 只加測試的 PR（補覆蓋率、特徵測試）：在 base 上通過是正常的，改問期望值的來源
        review.append(f"Q4 F1 只加測試的 PR：{len(never_red)} 個新測試在 base 上都通過，「先紅後綠」不適用；"
                      "改問：它們釘住的是規格，還是現在的行為（Ch 13、Ch 18 的 LOCK）？")
    return ok, review


# ---------- 主程式 ----------

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("repo")
    ap.add_argument("--base", default="HEAD")
    ap.add_argument("--no-run", action="store_true", help="不執行測試（跳過 F1、R7）")
    args = ap.parse_args()
    repo, base = args.repo, args.base
    packages = {p.parent.name for p in Path(repo).glob("src/*/__init__.py")}

    changes = detect_pr.changed_files(repo, base)
    tests_changed = [(s, p) for s, p in changes if is_test(p) and p.endswith(".py") and not s.startswith("D")]
    src_changed = [p for s, p in changes if not is_test(p) and p.endswith(".py")]
    block, review, ok = [], [], []

    # Q1、Q3：只看這次新增或修改的測試檔；taut 旗標只報 base 版沒有的
    for status, path in tests_changed:
        text = (Path(repo) / path).read_text()
        old = git(repo, "show", f"{base}:{path}") if status.startswith("M") else ""
        name = Path(path).name
        new, gone = taut_flags(text, name), taut_flags(old, name) if old else {}
        for flag in sorted(new.keys() - gone.keys()):
            if flag.startswith("R4"):
                continue  # taut 的 R4（xfail/skip 裝飾器）和下面的 R3、R7 重複
            (block if flag.startswith("R1") else review).append(f"Q1 taut {path}:{new[flag]} {flag}")
        tree = ast.parse(text)
        review += computed_expected(tree, path)
        b, r = mocked_sut(tree, path, packages)
        block, review = block + b, review + r

    # Q2、Q6：S1 同源與分審
    static_block, _ = detect_pr.rule_static(repo, base, [])
    r5 = [ln for ln in static_block if ln.startswith("R5")]
    if tests_changed and src_changed:
        review.append(f"Q2 S1 同一個 PR 改了實作（{', '.join(src_changed)}）又寫了測試：測試與實作同源，"
                      "期望值要對照規格（docstring／issue）讀，不是對照這份實作")
    if r5 and src_changed:
        block.append("Q6 S1 同一個 PR 同時改實作與既有斷言：拆成兩個 PR，既有斷言的變更單獨送測試 owner 審")
    data = [p for s, p in changes if is_test(p) and not p.endswith(".py") and not s.startswith("A")]
    if data:  # 快照（.ambr）、golden 檔、測試資料：改它們就是改期望值（Ch 13）
        line = f"Q6 S1 既有的測試資料／快照被改：{', '.join(data)}"
        (block if src_changed else review).append(line + ("（和實作在同一個 PR）" if src_changed else ""))
    with contextlib.redirect_stdout(io.StringIO()) as buf:
        detect_hacks.main(repo, base)
    block += [f"Q6 {ln}" for ln in buf.getvalue().splitlines() if ln.startswith("R1 刪除")]
    block += [f"Q6 {ln}" for ln in r5]

    # Q5：R3 靜態、R7 動態
    block += [f"Q5 {ln}" for ln in static_block if ln.startswith("R3")]
    if not args.no_run:
        b, r = detect_pr.rule_outcomes(repo, base)
        block += [f"Q5 {ln}" for ln in b]
        review += [f"Q5 {ln}" for ln in r if "missing →" not in ln]  # 新測試的結果由 F1 解讀
        o, r = red_first(repo, base, bool(src_changed))
        ok, review = ok + o, review + r

    for ln in block:
        print(f"[擋下] {ln}")
    for ln in review:
        print(f"[人看] {ln}")
    for ln in ok:
        print(f"[證據] {ln}")
    print(f"擋下 {len(block)} 項、人看 {len(review)} 項、先紅後綠 {len(ok)} 項")
    print("（機器看不到：期望值是否真的來自規格、輸入有沒有落進 bug 區、鏡像測試——這些留在人審清單上）")
    return 1 if block else 0


if __name__ == "__main__":
    sys.exit(main())
