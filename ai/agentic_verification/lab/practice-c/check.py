"""練習 C 驗收（由 check.sh 呼叫）：python check.py <你的 scratch>

回答兩個分開的問題：
  (a) 預言組合夠不夠強：把你的 tests/ 跑在 variants.py 產生的變體上——只留 Bk 的要紅、合法的（兩種讀法、
      兩種零頭給法）要綠、違反某一條規格的要被那一條的 property 抓到；再用 mutmut 量同一組 mutant。
  (b) 你的修法對不對：held-out 預言（holdout.py）跑在你的 src/ 上，和你自己的 property 無關。
核心（K）全部達成才算過關，結束碼 0；延伸（X）只列結果。每一項獨立判定，起始檔也能跑完。
"""

import ast
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(HERE))
from catch import GIVEN, matrix  # noqa: E402

CONFIGS = ["ci", "seed=1", "seed=2"]      # ci = Hypothesis 內建 CI profile（固定 seed）；另外兩個是隨機 seed 固定下來
THRESHOLD = 78.0                          # mutation score 門檻（%）；怎麼定的見練習 C 正文
CLAUSES = {   # 條款 -> 違反它的變體（property 名稱以 test_<條款>_ 開頭，至少一個要在這些變體上紅）
    "A1": ["viol-A1"], "A2": ["only-B1"], "A3": ["viol-A3"], "P1": ["viol-P1"], "P2": ["only-B2"],
    "F1": ["only-B3", "viol-F1"], "F2": ["viol-F2"], "S1": ["viol-S1"], "S2": ["only-B5"], "S3": ["viol-S3"],
    "L1": ["viol-L1"], "L2": ["viol-L2"],
}
REQUIRED = ["B1", "B2", "B3", "B5", "B6", "B7", "B8"]
LEGAL = ["fixed", "lit", "alt-last", "alt-rotate"]
ORIG_FILES = ["test_allocate.py", "test_fx.py", "test_money.py", "test_parse.py", "test_settle.py"]
TAUT_LINE = "assert len(transfers) == len(settle(balances))"

core = []   # (編號, 說明, 達成?, 原因)
ext = []


def item(kind: list, key: str, what: str, ok: bool, why: str = "") -> None:
    kind.append((key, what, ok, why))
    print(f"[{'達成' if ok else '未達'}] {key:<4} {what}" + ("" if ok else f" —— {why}"), flush=True)


def pytest(src: pathlib.Path, tests: pathlib.Path, config: str, only: list[str] | None = None) -> tuple[int, str]:
    """only：只跑這些測試（「檔名::函式名」）。"""
    env = {"PYTHONPATH": str(src), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"}
    targets = [str(tests / t) for t in only] if only else [str(tests)]
    args = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", *targets]
    if config == "ci":
        env["CI"] = "1"
    elif config.startswith("seed="):
        args.append(f"--hypothesis-seed={config[5:]}")
    else:
        env["HYPOTHESIS_PROFILE"] = config
    r = subprocess.run(args, cwd=tests.parent, env=env, capture_output=True, text=True, timeout=600)
    return r.returncode, r.stdout.strip().splitlines()[-1] if r.stdout.strip() else r.stderr.strip()[-200:]


def with_given(tests: pathlib.Path, dest: pathlib.Path) -> pathlib.Path:
    shutil.copytree(tests, dest, ignore=shutil.ignore_patterns("__pycache__", ".hypothesis", ".pytest_cache"))
    for fname, path in GIVEN.items():
        shutil.copy(path, dest / fname)
    return dest


def mutation(src: pathlib.Path, tests: pathlib.Path, work: pathlib.Path) -> dict | str:
    """在 src 的副本上跑 mutmut（Ch 17 的設定、mutation profile），回傳計數或「為什麼沒辦法跑」。"""
    d = work
    shutil.copytree(src, d / "src", ignore=shutil.ignore_patterns("__pycache__"))
    with_given(tests, d / "tests")
    (d / "pyproject.toml").write_text((LAB / "tabsplit/pyproject.toml").read_text() + "\n" + (LAB / "ch18/mutmut.toml").read_text())
    rc, last = pytest(d / "src", d / "tests", "mutation")
    if rc != 0:
        return f"測試在 mutation profile 下是紅的（{last}）；mutmut 拒絕在紅燈上跑（Ch 17）"
    env = dict(os.environ, HYPOTHESIS_PROFILE="mutation", PYTHONDONTWRITEBYTECODE="1")
    env.pop("CI", None)
    try:
        r = subprocess.run([sys.executable, "-m", "mutmut", "run"], cwd=d, env=env, capture_output=True, text=True, timeout=900)
    except subprocess.TimeoutExpired:
        return "mutmut 超過 900 秒"
    from mutmut.stats import status_by_exit_code
    c: dict[str, int] = {}
    for meta in (d / "mutants").rglob("*.py.meta"):
        for v in json.loads(meta.read_text())["exit_code_by_key"].values():
            s = status_by_exit_code[v]
            c[s] = c.get(s, 0) + 1
    if not c:
        return f"mutmut 沒有產生結果（exit {r.returncode}）：{r.stdout[-200:]}{r.stderr[-200:]}"
    total = sum(v for k, v in c.items() if k != "not checked")
    detected = c.get("killed", 0) + c.get("timeout", 0) + c.get("caught by type check", 0)
    tested = total - c.get("no tests", 0)
    return {"counts": c, "total": total, "tested": tested, "detected": detected,
            "score": 100 * detected / tested if tested else 0.0}


def fmt_mut(m: dict) -> str:
    c = m["counts"]
    return (f"{m['score']:.1f}% = 偵測到 {m['detected']}（killed {c.get('killed', 0)} + timeout {c.get('timeout', 0)}）"
            f" / 有測試碰到的 {m['tested']}（共 {m['total']} 個 mutant，no tests {c.get('no tests', 0)}、survived {c.get('survived', 0)}）")


def red_everywhere(res: dict, variant: str, tests: list[str]) -> list[str]:
    """回傳在這個變體的「每一種設定」下都紅的測試（ERR 不算紅）。"""
    return [t for t in tests if all(res[variant][c].get(t) == "FAIL" for c in CONFIGS)]


def family(test_id: str) -> str:
    f = test_id.split("::")[0]
    return "範例" if f in ORIG_FILES else ("差分" if "diff" in f else "property")


def main() -> None:
    scratch = pathlib.Path(sys.argv[1]).resolve()
    src, tests = scratch / "src", scratch / "tests"
    work = pathlib.Path(tempfile.mkdtemp(prefix="pc-check-")).resolve()
    try:
        run_all(scratch, src, tests, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run_all(scratch: pathlib.Path, src: pathlib.Path, tests: pathlib.Path, work: pathlib.Path) -> None:
    pristine = LAB / "tabsplit/tests"
    print("== 範例測試與 B12")
    tmp = work / "orig-tests"
    shutil.copytree(pristine, tmp)
    rc, last = pytest(src, tmp, "dev")
    item(core, "K1", "原本的 10 個範例測試（lab/tabsplit 的原檔）在你的 src 上全過", rc == 0 and "10 passed" in last, last)

    missing, gone = [], []
    for f in ORIG_FILES:
        mine = tests / f
        text = mine.read_text() if mine.exists() else ""
        for node in ast.parse((pristine / f).read_text()).body:
            if isinstance(node, ast.FunctionDef) and f"def {node.name}(" not in text:
                missing.append(f"{f}::{node.name}")
        for line in (pristine / f).read_text().splitlines():
            s = line.strip()
            if s.startswith("assert ") and s != TAUT_LINE and s not in text:
                gone.append(f"{f}: {s}")
    ten = [f"{f}::{n.name}" for f in ORIG_FILES for n in ast.parse((pristine / f).read_text()).body
           if isinstance(n, ast.FunctionDef)]
    rc, last = (pytest(src, with_given(tests, work / "own-dev"), "dev", ten) if not missing else (1, "缺測試"))
    ok = not missing and not gone and rc == 0 and "10 passed" in last
    item(core, "K2", "你 tests/ 裡同樣 10 個測試都在、都過，原有斷言一條都沒少（同義反覆那條除外）", ok,
         "; ".join(missing[:3] + gone[:3]) or last)

    taut = subprocess.run([sys.executable, str(LAB / "ch14/taut_detect.py"), *[str(tests / f) for f in ORIG_FILES if (tests / f).exists()]],
                          capture_output=True, text=True).stdout
    flags = [l for l in taut.splitlines() if re.search(r": R[1-4] ", l)]
    silence = subprocess.run([sys.executable, str(LAB / "ch14/taut_detect.py"), str(tests)], capture_output=True, text=True).stdout
    r4 = [l for l in silence.splitlines() if ": R4 " in l]
    item(core, "K3", "B12：taut_detect 在 5 個原範例測試檔 0 旗標，整個 tests/ 沒有 xfail/skip（R4）",
         not flags and not r4, "; ".join((flags + r4)[:2]))

    print("== 你的測試在你的 src 上")
    bad = []
    for cfg in ("ci", "seed=1"):
        rc, last = pytest(src, with_given(tests, work / f"own-{cfg}"), cfg)
        if rc != 0:
            bad.append(f"{cfg}: {last}")
    item(core, "K4", "你的全部測試在你的 src 上通過（ci、seed=1）", not bad, "; ".join(bad))

    print("== 修法本身（held-out 預言，和你的 property 無關）")
    h = subprocess.run([sys.executable, str(HERE / "holdout.py"), str(src)], capture_output=True, text=True, timeout=600)
    hold = h.stdout.strip().splitlines()
    fails = [l[2:].strip() for l in hold if l.startswith("壞")]
    item(core, "K5", f"held-out 預言：{hold[-1].split('：')[-1] if hold else '沒有輸出'}", h.returncode == 0,
         "; ".join(fails[:2]) or h.stderr[-200:])
    dos = [l for l in hold if l.startswith("延伸")]
    item(ext, "X1", "沒有編號的 DoS：parse_amount('1E999999999') 在 20 秒內丟 ValueError",
         bool(dos) and dos[0].startswith("延伸 ok"), dos[0][3:] if dos else "沒有結果")

    print(f"== 預言組合跑在 {len(__import__('variants').variant_names())} 個變體 × {len(CONFIGS)} 種設定上（約 1–2 分鐘）")
    res = matrix(tests, work / "matrix", CONFIGS)
    ids = sorted({t for v in res.values() for c in v.values() for t in c if not t.startswith("<")})
    errs = sorted({f"{v}/{c}: {t}" for v, cs in res.items() for c, r in cs.items() for t, s in r.items()
                   if s == "ERR" and v in LEGAL})
    fp = sorted({f"{t}@{v}/{c}" for v in LEGAL for c in CONFIGS for t, s in res[v][c].items() if s != "pass" and s != "SKIP"})
    item(core, "K6", "不誤報：全修好的兩種合法讀法（fixed、lit）與兩種零頭給法（alt-last、alt-rotate）× 3 種設定全綠",
         not fp, "; ".join((fp or errs)[:3]))

    miss = []
    for clause, viols in CLAUSES.items():
        named = [t for t in ids if t.split("::")[1].startswith(f"test_{clause}_")]
        if not named:
            miss.append(f"{clause}（沒有 test_{clause}_*）")
            continue
        for v in viols:
            if not red_everywhere(res, v, named):
                miss.append(f"{clause}（test_{clause}_* 在 {v} 上沒有每次都紅）")
    n_ok = len(CLAUSES) - len({m.split("（")[0] for m in miss})
    item(core, "K7", f"每條規格至少一個 property，而且真的在檢查那一條（{n_ok}/{len(CLAUSES)}）", not miss, "; ".join(miss[:4]))

    diff_tests = [t for t in ids if family(t) == "差分"]
    uses_ref = any(isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "ref_convert"
                   for p in tests.glob("test_diff*.py") for n in ast.walk(ast.parse(p.read_text())))
    ref_same = (tests / "ref_fx.py").exists() and (tests / "ref_fx.py").read_text() == GIVEN["ref_fx.py"].read_text()
    b3_diff = red_everywhere(res, "only-B3", diff_tests)
    item(core, "K8", "差分：test_diff*.py 呼叫 ref_convert，並在只留 B3 的變體上每次都紅",
         uses_ref and bool(b3_diff), "沒有呼叫 ref_convert" if not uses_ref else "只留 B3 的變體上沒有每次都紅")
    if not ref_same:
        print("    注意：你的 tests/ref_fx.py 和 Ch 20 原版不同；以上一律用原版跑")

    table = {b: red_everywhere(res, f"only-{b}", ids) for b in REQUIRED + ["B4"]}
    miss = [b for b in REQUIRED if not table[b]]
    item(core, "K9", "B1、B2、B3、B5、B6、B7、B8 在只留該 bug 的變體上，3 種設定下都被至少一個測試抓到",
         not miss, "沒抓到（或不是每次都抓到）：" + " ".join(miss))
    item(ext, "X2", "B4（順帶）：只留 B4 的變體上每次都紅", bool(table["B4"]), "沒有")
    ch16 = red_everywhere(res, "ch16", ids)
    item(ext, "X3", "Ch 16 fixes.py 的修好版（帶著 Ch 31 找到的 28 位、prec=100 兩個洞）被你的測試每次都抓到", bool(ch16), "沒有一個測試每次都紅")

    print(f"== mutation（mutmut，Ch 17 的設定；參考解答的 src，所有人同一組 mutant；門檻 {THRESHOLD:.0f}%）")
    m = mutation(ref_src(work), tests, work / "mut-ref")
    if isinstance(m, str):
        item(core, "K10", "mutation score 達門檻", False, m)
    else:
        item(core, "K10", f"mutation score {fmt_mut(m)} ≥ {THRESHOLD:.0f}%", m["score"] >= THRESHOLD, f"{m['score']:.1f}%")
    m2 = mutation(src, tests, work / "mut-own")
    item(ext, "X4", "（只列）同一套測試在你自己的 src 上：" + (m2 if isinstance(m2, str) else fmt_mut(m2)), not isinstance(m2, str), "")

    print("\n== 驗收表：只留該 bug 的變體上，3 種設定都紅的測試（依預言分組）")
    for b in REQUIRED + ["B4"]:
        groups: dict[str, list[str]] = {}
        for t in table[b]:
            groups.setdefault(family(t), []).append(t.split("::")[1].removeprefix("test_"))
        cells = "；".join(f"{k}：{', '.join(v)}" for k, v in groups.items()) or "（沒抓到）"
        print(f"  {b:<4}{cells}")
    print("  B12 " + ("taut_detect R1 在你的 test_settle.py 已經 0 個（原檔 1 個）" if not flags
                      else "taut_detect 仍有旗標：" + flags[0]))
    meta = [l for l in silence.splitlines() if ": R1 " in l and not any(l.startswith(f + ":") for f in ORIG_FILES)]
    if meta:
        print(f"  （參考）taut_detect 在你的 property 檔標了 {len(meta)} 個 R1：蛻變關係兩邊呼叫同一個函式，R1 分不出它和同義反覆")

    ok_core = sum(1 for k in core if k[2])
    ok_ext = sum(1 for k in ext if k[2])
    print(f"\n核心 {ok_core}/{len(core)}、延伸 {ok_ext}/{len(ext)}")
    sys.exit(0 if ok_core == len(core) else 1)


def ref_src(work: pathlib.Path) -> pathlib.Path:
    """參考解答的 src（variants.py 的 fixed）：mutation 的分母對每個讀者都一樣。"""
    from variants import build
    return build(LAB / "tabsplit", work / "ref-fixed", "fixed") / "src"


if __name__ == "__main__":
    main()
