"""Ch 46：在一個 repo 上跑「它自己有的」驗證層，把結果寫成報告 JSON（assess.py 的輸入）。

用法：python collect.py <repo> <out.json> [--heldout <holdout.py>] [--merge <外部證據.json>]
  只跑 repo 裡找得到的東西：沒有 scripts/verify.sh 就沒有 gate 欄位，沒有 [tool.mutmut] 就沒有 mutation。
  --heldout：repo 外的驗收預言（練習 C 的 holdout.py），以 `python -B holdout.py <repo>/src` 執行。
  --merge：把外部紀錄（reviewer 基準、agent eval、合併歷史）合併進報告。這些不是 collect 量的。
會在 repo 裡留下 mutants/（mutmut 的工作目錄）；請在 scratch 副本上跑。
"""

import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import time

CLEAN = {k: v for k, v in os.environ.items()
         if k not in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH", "PYTHONSTARTUP", "HYPOTHESIS_PROFILE")}
CLEAN["PYTHONDONTWRITEBYTECODE"] = "1"


def run(cmd: list[str], cwd: pathlib.Path, **env: str) -> tuple[int, str, float]:
    t0 = time.monotonic()
    p = subprocess.run(cmd, cwd=cwd, env={**CLEAN, **env}, capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr, round(time.monotonic() - t0, 2)


def count(pattern: str, text: str) -> int:
    m = re.search(r"(\d+) " + pattern, text)
    return int(m.group(1)) if m else 0


def main(argv: list[str]) -> int:
    repo, out = pathlib.Path(argv[0]).resolve(), pathlib.Path(argv[1])
    opt = {argv[i]: argv[i + 1] for i in range(2, len(argv) - 1, 2)}
    py = sys.executable
    rep: dict = {"schema": "ch46-report/1"}

    # 測試：模擬 CI（CI=1 → Hypothesis 的 ci profile，固定 seed）
    rc, txt, secs = run([py, "-m", "pytest", "-q", "-p", "no:cacheprovider"], repo, CI="1")
    rep["tests"] = {"passed": count("passed", txt), "failed": count("failed", txt) + count("error", txt),
                    "seconds": secs, "env": "CI=1"}

    # 行覆蓋率：只當參考，ladder.toml 不拿它計分
    with tempfile.TemporaryDirectory() as tmp:
        cov = {"COVERAGE_FILE": f"{tmp}/.coverage", "CI": "1"}
        run([py, "-m", "coverage", "run", "--source=src", "-m", "pytest", "-q", "-p", "no:cacheprovider"], repo, **cov)
        _, txt, _ = run([py, "-m", "coverage", "report"], repo, **cov)
        m = re.search(r"^TOTAL\s.*?(\d+)%\s*$", txt, re.M)
        if m:
            rep["coverage"] = {"line_pct": int(m.group(1))}

    # 確定性護欄：repo 自己的 gate（練習 B 的 verify.sh），--all 把每層都跑完
    if (repo / "scripts/verify.sh").is_file():
        rc, txt, secs = run(["bash", "scripts/verify.sh", ".", "--all"], repo)
        layers = dict(re.findall(r"^\[verify\] L\d\s+(\S+)\s+(PASS|FAIL|WARN|BROKEN)", txt, re.M))
        rep["gate"] = {"verdict": {0: "PASS", 1: "FAIL", 3: "BROKEN"}.get(rc, f"exit {rc}"),
                       "layers": layers, "seconds": secs}

    # 同義反覆偵測（建議性）
    taut = next(iter(sorted(repo.glob("tools/taut_detect.py"))), None)
    if taut:
        _, txt, secs = run([py, "-B", str(taut), "tests"], repo)
        rep["taut"] = {"flags": len(re.findall(r"^\S+:\d+: R\d", txt, re.M)), "seconds": secs}

    # mutation：只在 repo 設定了 mutmut 時跑；分數 = (killed + timeout) / 有測試碰到的（練習 C 的定義）
    pyproject = repo / "pyproject.toml"
    if pyproject.is_file() and "[tool.mutmut]" in pyproject.read_text():
        _, _, secs = run(["mutmut", "run"], repo, HYPOTHESIS_PROFILE="mutation")
        from mutmut.stats import status_by_exit_code
        st = [status_by_exit_code[v] for meta in (repo / "mutants").rglob("*.py.meta")
              for v in json.loads(meta.read_text())["exit_code_by_key"].values()]
        detected = st.count("killed") + st.count("timeout")
        covered = len(st) - st.count("no tests") - st.count("not checked")
        rep["mutation"] = {"detected": detected, "covered": covered, "total": len(st),
                           "score": round(detected / covered, 3) if covered else None, "seconds": secs}

    # repo 外的 held-out 驗收
    if "--heldout" in opt:
        _, txt, secs = run([py, "-B", opt["--heldout"], str(repo / "src")], repo)
        m = re.search(r"held-out：(\d+)/(\d+)", txt)
        if m:
            rep["heldout"] = {"passed": int(m.group(1)), "total": int(m.group(2)), "seconds": secs}

    if "--merge" in opt:
        rep.update(json.loads(pathlib.Path(opt["--merge"]).read_text()))
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
