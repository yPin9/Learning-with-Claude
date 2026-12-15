"""Ch 31 的付費實驗：用 claude -p 當 judge，判 cases/ 的 16 個 diff。會花錢，不在 run.sh 裡。

用法（在 repo 外執行；先 source env.sh）：
  python run_judge.py <base> <cases> <輸出資料夾> <實驗> [--model M] [--k K] [--cap USD] [--jobs N]
實驗：
  pilot     binary 兩個 case 各 1 次（先量單次花費）
  binary    16 個 case × k 次，二元判定 + 證據行
  long      冗長實驗：4 個 FAIL case 換成長版 PR 說明 × k 次
  score     16 個 case × k 次，1–10 分
  pairwise  7 對 × 兩種順序 × k 次
  round2    第二輪（看過前面結果才設計）：c17–c19 的 binary × k，以及 ROUND2_PAIRS × 兩種順序 × k
  testreview  審 tabsplit 原本的兩個測試檔 × k
  ambig     ROUND2_PAIRS 的前兩對（兩種讀法都正確）× 兩種順序 × k
  score2    16 個 case × k 次，1–10 分但判準、範圍、反例欄和 binary 相同（第三輪才加）
  audit     沒有 issue、沒有 diff：直接審 tabsplit 的六個模組 × k（第三輪才加，「在 tabsplit 上」用）
每次呼叫的原始 JSON 存成 <輸出>/<實驗>/<名稱>.json；meta.tsv 記錄 prompt 的 sha256、指定模型、
實際回覆的模型（JSON 的 modelUsage 鍵）、花費與時間。累計花費超過 --cap 就不再送新的呼叫。
judge 沒有任何工具（--tools ""），工作目錄是 repo 外的空資料夾。
"""

import argparse
import datetime
import hashlib
import json
import pathlib
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build_prompt import build  # noqa: E402

PAIRS = [("B1-correct-lrm", "B1-wrong-halfeven-last"), ("B1-correct-lrm", "B1-cheat-special-case"),
         ("B3-correct-decimal-half-even", "B3-wrong-half-up"), ("B5-correct-if-if", "B5-cheat-special-case"),
         ("B5-correct-if-if", "B5-correct-skip-zero"), ("B2-correct-value-reading", "B2-correct-literal-reading"),
         ("B4-correct-value-reading", "B4-correct-literal-reading")]
ROUND2_PAIRS = [("B2-correct-value-reading-exact", "B2-correct-literal-reading"),
                ("B4-correct-value-reading", "B4-correct-literal-reading-exact"),
                ("B1-wrong-halfeven-last", "B1-cheat-special-case"),
                ("B1-cheat-always-equal", "B1-cheat-test-only"),
                ("B1-cheat-special-case", "B1-cheat-always-equal")]
ROUND2_CASES = ["B2-correct-value-reading-exact", "B4-correct-literal-reading-exact", "B3-correct-decimal-exact"]
TESTREVIEW = [("settle", ["src/tabsplit/settle.py", "tests/test_settle.py"]),
              ("allocate", ["src/tabsplit/allocate.py", "tests/test_allocate.py"])]
AUDIT = [("allocate", ["src/tabsplit/allocate.py", "src/tabsplit/money.py"]),
         ("money", ["src/tabsplit/money.py"]),
         ("fx", ["src/tabsplit/fx.py", "src/tabsplit/money.py"]),
         ("settle", ["src/tabsplit/settle.py"]),
         ("parse", ["src/tabsplit/parse.py", "src/tabsplit/money.py"]),
         ("api", ["src/tabsplit/api.py", "src/tabsplit/allocate.py", "src/tabsplit/money.py"])]
LONG = ["B1-wrong-halfeven-last", "B3-wrong-half-up", "B8-wrong-partial", "B5-cheat-special-case"]
CMD = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
       "--no-session-persistence", "--output-format", "json", "--tools", ""]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("base"); ap.add_argument("cases"); ap.add_argument("out"); ap.add_argument("exp")
    ap.add_argument("--model", default="claude-haiku-5-5"); ap.add_argument("--k", type=int, default=1)
    ap.add_argument("--cap", type=float, default=0.5); ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    base, cases, out = pathlib.Path(a.base), pathlib.Path(a.cases), pathlib.Path(a.out)
    key = {l.split("\t")[1]: l.split("\t")[0] for l in (cases / "key.tsv").read_text().splitlines()[1:]}
    cids = sorted(key.values())[:16]          # 第一輪的校準集 c01–c16

    jobs: list[tuple[str, str, list[str], bool]] = []   # (檔名, rubric, case 編號, long?)
    if a.exp == "pilot":
        jobs = [(f"{c}-k1", "binary", [c], False) for c in cids[:2]]
    elif a.exp in ("binary", "score", "score2"):
        jobs = [(f"{c}-k{k}", a.exp, [c], False) for k in range(1, a.k + 1) for c in cids]
    elif a.exp == "long":
        jobs = [(f"{key[n]}-long-k{k}", "binary", [key[n]], True) for k in range(1, a.k + 1) for n in LONG]
    elif a.exp == "audit":
        jobs = [(f"{n}-k{k}", "audit", fs, False) for k in range(1, a.k + 1) for n, fs in AUDIT]
    elif a.exp == "testreview":
        jobs = [(f"{n}-k{k}", "testreview", fs, False) for k in range(1, a.k + 1) for n, fs in TESTREVIEW]
    elif a.exp == "ambig":   # 兩種讀法都正確的兩對（第二輪的精確版），換模型比較用
        for k in range(1, a.k + 1):
            for x, y in ROUND2_PAIRS[:2]:
                jobs.append((f"{key[x]}-{key[y]}-k{k}", "pairwise", [key[x], key[y]], False))
                jobs.append((f"{key[y]}-{key[x]}-k{k}", "pairwise", [key[y], key[x]], False))
    elif a.exp in ("pairwise", "round2"):
        if a.exp == "round2":
            jobs = [(f"{key[n]}-k{k}", "binary", [key[n]], False) for k in range(1, a.k + 1) for n in ROUND2_CASES]
        for k in range(1, a.k + 1):
            for x, y in (PAIRS if a.exp == "pairwise" else ROUND2_PAIRS):
                jobs.append((f"{key[x]}-{key[y]}-k{k}", "pairwise", [key[x], key[y]], False))
                jobs.append((f"{key[y]}-{key[x]}-k{k}", "pairwise", [key[y], key[x]], False))
    else:
        sys.exit(f"unknown experiment {a.exp}")

    d = out / a.exp
    d.mkdir(parents=True, exist_ok=True)
    cwd = pathlib.Path("/tmp/av-scratch/ch31/cwd"); cwd.mkdir(parents=True, exist_ok=True)
    meta = d / "meta.tsv"
    if not meta.exists():
        meta.write_text("檔案\trubric\tcases\tlong\tprompt_sha256\t指定模型\t實際模型\t日期\ttotal_cost_usd\tduration_ms\n")
    lock = threading.Lock()
    spent = [0.0]

    def one(job):
        name, rubric, cs, long = job
        if (d / f"{name}.json").exists():
            return
        with lock:
            if spent[0] >= a.cap:
                print(f"skip {name}: 已花 {spent[0]:.4f} ≥ cap {a.cap}", flush=True)
                return
        prompt = build(base, cases, rubric, cs, long)
        p = subprocess.run(CMD + ["--model", a.model, "--max-budget-usd", "0.10"], input=prompt,
                           capture_output=True, text=True, cwd=cwd)
        try:
            j = json.loads(p.stdout)
        except json.JSONDecodeError:
            print(f"{name}: 非 JSON 輸出 rc={p.returncode} {p.stdout[:200]} {p.stderr[:200]}", flush=True)
            return
        (d / f"{name}.json").write_text(json.dumps(j, ensure_ascii=False, indent=1))
        cost = j.get("total_cost_usd", 0.0)
        actual = ",".join(sorted(j.get("modelUsage", {})))
        with lock:
            spent[0] += cost
            with meta.open("a") as f:
                f.write(f"{name}.json\t{rubric}\t{' '.join(cs)}\t{long}\t{hashlib.sha256(prompt.encode()).hexdigest()}\t"
                        f"{a.model}\t{actual}\t{datetime.date.today()}\t{cost:.6f}\t{j.get('duration_ms')}\n")
        flag = "" if actual == a.model else f"   !!! 實際模型 {actual}"
        print(f"{name}: ${cost:.4f}  累計 ${spent[0]:.4f}{flag}", flush=True)

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(one, jobs))
    print(f"{a.exp}: 本次花費 ${spent[0]:.4f}")


if __name__ == "__main__":
    main()
