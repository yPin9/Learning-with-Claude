"""練習 C：把一整個 tests/ 目錄（範例測試 + property + 差分）跑在每個變體上，記下每個測試的結果。

用法：python catch.py <tests 目錄> <工作目錄> [config ...]   →  印出 JSON：{變體: {config: {測試 ID: pass|FAIL|ERR}}}
config：ci（Hypothesis 內建 ci profile，固定 seed）、seed=N（dev profile + --hypothesis-seed=N）。預設 ci seed=1 seed=2。
測試目錄裡的 conftest.py、ref_fx.py 一律換成練習給的原版（given/），讀者改了也不算數。
"""

import json
import pathlib
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
sys.path.insert(0, str(HERE))
from variants import build, variant_names  # noqa: E402

GIVEN = {"conftest.py": HERE / "given/tests/conftest.py", "ref_fx.py": LAB / "ch20/py/ref_fx.py"}


def run(variant: pathlib.Path, config: str, xml: pathlib.Path) -> dict[str, str]:
    env = {"PYTHONPATH": str(variant / "src"), "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8",
           "PYTHONDONTWRITEBYTECODE": "1"}
    args = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={xml}", "tests"]
    if config == "ci":
        env["CI"] = "1"
    else:
        args.append(f"--hypothesis-seed={config.removeprefix('seed=')}")
    try:
        subprocess.run(args, cwd=variant, env=env, capture_output=True, text=True, timeout=300)
    except subprocess.TimeoutExpired:
        return {"<timeout>": "ERR"}
    out: dict[str, str] = {}
    if not xml.exists():
        return {"<collection>": "ERR"}
    for tc in ET.parse(xml).getroot().iter("testcase"):
        name = f"{tc.get('classname', '').rsplit('.', 1)[-1]}.py::{tc.get('name')}"
        f, e = tc.find("failure"), tc.find("error")
        if e is not None:
            out[name] = "ERR"
        elif f is not None:
            msg = f.get("message") or ""
            # health check、產生器自己出錯：不是「抓到」
            bad = any(k in msg for k in ("FailedHealthCheck", "Unsatisfiable", "InvalidArgument"))
            out[name] = "ERR" if bad else "FAIL"
        elif tc.find("skipped") is not None:
            out[name] = "SKIP"
        else:
            out[name] = "pass"
    return out or {"<collection>": "ERR"}


def matrix(tests: pathlib.Path, work: pathlib.Path, configs: list[str],
           names: list[str] | None = None) -> dict[str, dict[str, dict[str, str]]]:
    """回傳 {變體: {config: {測試 ID: pass|FAIL|ERR|SKIP}}}。"""
    src = LAB / "tabsplit"
    names = names or variant_names()
    vs = {}
    for n in names:
        d = build(src, work / n, n)
        shutil.rmtree(d / "tests")
        shutil.copytree(tests, d / "tests", ignore=shutil.ignore_patterns("__pycache__", ".hypothesis", ".pytest_cache"))
        for fname, path in GIVEN.items():
            shutil.copy(path, d / "tests" / fname)
        vs[n] = d
    jobs = [(n, c) for n in names for c in configs]
    with ThreadPoolExecutor(4) as ex:
        res = list(ex.map(lambda j: run(vs[j[0]], j[1], work / f"{j[0]}-{j[1]}.xml"), jobs))
    out: dict[str, dict[str, dict[str, str]]] = {}
    for (n, c), r in zip(jobs, res):
        out.setdefault(n, {})[c] = r
    return out


if __name__ == "__main__":
    summary = "--summary" in sys.argv
    args = [a for a in sys.argv[1:] if a != "--summary"]
    tests_dir, work_dir = pathlib.Path(args[0]).resolve(), pathlib.Path(args[1]).resolve()
    configs = args[2:] or ["ci", "seed=1", "seed=2"]
    res = matrix(tests_dir, work_dir, configs)
    if not summary:
        print(json.dumps(res, ensure_ascii=False))
    else:   # 每個變體：每種設定都紅的測試（* = 只在部分設定紅）
        for v, cs in res.items():
            ids = sorted({t for r in cs.values() for t in r})
            always = [t.split("::")[1].removeprefix("test_") for t in ids if all(cs[c].get(t) == "FAIL" for c in configs)]
            some = [t.split("::")[1].removeprefix("test_") + "*" for t in ids
                    if any(cs[c].get(t) == "FAIL" for c in configs) and not all(cs[c].get(t) == "FAIL" for c in configs)]
            print(f"{v:<11} " + (", ".join(always + some) or "（全綠）"))
