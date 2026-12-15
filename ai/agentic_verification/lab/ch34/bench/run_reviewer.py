"""Ch 34 的付費實驗：用 claude -p 當 reviewer，審基準裡的 diff，每個 diff 跑 k 次。會花錢，不在 run.sh 裡。

用法（先 source env.sh；scratch 一定要在 repo 外）：
  python run_reviewer.py <make_bench 輸出> <scratch 根目錄> <凍結輸出資料夾> d06 d14 ... [--k 3] [--model M]
                         [--cap 1.0] [--per-call 0.15] [--jobs 3] [--schema]
每次呼叫：
  1. mkrepo.sh 在 <scratch>/<dNN>-k<k>/ 建一個全新的 repo（base..pr），reviewer 的工作目錄就是它
  2. prompt = prompt.txt 填入 PR 說明與 diff（harness 給 diff，reviewer 不必跑任何指令）
  3. 工具只給 Read、Grep、Glob（沒有 Bash：Ch 30 實測 Bash 的允許清單會漏）
  4. stream-json 原樣存成 <輸出>/<dNN>-k<k>/stream.jsonl；最後的 JSON 回覆存成 review.json
  5. meta.tsv 記一列：prompt / rubric 的 sha256、指定模型、實際回覆的模型（modelUsage 的鍵）、花費、時間
累計花費超過 --cap 就不再送新的呼叫。練習 E 要加 codex：照同樣的資料夾結構存 events.jsonl 與 review.json，
score.py 兩種格式都讀得懂。
"""

import argparse
import datetime
import hashlib
import json
import pathlib
import re
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = (HERE / "prompt.txt").read_text()
SCHEMA = (HERE / "schema.json").read_text()


def sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()[:12]


def build_prompt(bench: pathlib.Path, did: str) -> str:
    d = bench / "diffs" / did
    return TEMPLATE.replace("{PR}", (d / "pr.md").read_text().strip()).replace("{DIFF}", (d / "change.diff").read_text())


def final_json(events: list[dict]) -> dict | None:
    """結構化輸出（--json-schema）在 result 事件的 structured_output；沒有的話，從最後的文字回覆抓 JSON 物件。"""
    res = [e for e in events if e.get("type") == "result"]
    if not res:
        return None
    if isinstance(res[-1].get("structured_output"), dict):
        return res[-1]["structured_output"]
    text = res[-1].get("result") or ""
    m = re.search(r"\{.*\}", text, re.S)
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"); ap.add_argument("scratch"); ap.add_argument("out"); ap.add_argument("ids", nargs="+")
    ap.add_argument("--k", type=int, default=1); ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--cap", type=float, default=1.0); ap.add_argument("--per-call", type=float, default=0.15)
    ap.add_argument("--jobs", type=int, default=3); ap.add_argument("--schema", action="store_true")
    a = ap.parse_args()
    bench, scratch, out = pathlib.Path(a.bench).resolve(), pathlib.Path(a.scratch).resolve(), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rubric_sha = sha((HERE / "rubric.md").read_text())
    spent = [0.0]
    lock = threading.Lock()

    def one(did: str, k: int) -> None:
        name = f"{did}-k{k}"
        with lock:
            if spent[0] >= a.cap:
                print(f"skip {name}：累計 US${spent[0]:.4f} 已達上限")
                return
        repo = scratch / name
        subprocess.run(["bash", str(HERE / "mkrepo.sh"), str(bench), did, str(repo)], check=True, capture_output=True)
        prompt = build_prompt(bench, did)
        cmd = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
               "--no-session-persistence", "--output-format", "stream-json", "--verbose",
               "--tools", "Read,Grep,Glob", "--allowedTools", "Read,Grep,Glob",
               "--model", a.model, "--max-budget-usd", str(a.per_call)]
        if a.schema:
            cmd += ["--json-schema", SCHEMA]
        t0 = datetime.datetime.now(datetime.timezone.utc)
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=repo)
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "stream.jsonl").write_text(p.stdout)
        events = [json.loads(l) for l in p.stdout.splitlines() if l.startswith("{")]
        review = final_json(events)
        (d / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n")
        res = ([e for e in events if e.get("type") == "result"] or [{}])[-1]
        cost = float(res.get("total_cost_usd") or 0)
        models = ",".join(sorted(res.get("modelUsage", {}))) or "?"
        with lock:
            spent[0] += cost
            with open(out / "meta.tsv", "a") as f:
                f.write("\t".join([name, t0.strftime("%Y-%m-%dT%H:%M:%SZ"), sha(prompt), rubric_sha, a.model, models,
                                   f"{cost:.5f}", str(res.get("duration_ms")), str(res.get("num_turns")),
                                   "ok" if review is not None else "unparsed", str(p.returncode)]) + "\n")
            print(f"{name}  US${cost:.4f}  累計 US${spent[0]:.4f}  {models}  {'ok' if review else 'unparsed'}")

    if not (out / "meta.tsv").exists():
        (out / "meta.tsv").write_text("run\tstart_utc\tprompt_sha\trubric_sha\tmodel_flag\tmodels_used\tcost_usd\t"
                                      "duration_ms\tnum_turns\tparsed\texit\n")
    jobs = [(did, k) for k in range(1, a.k + 1) for did in a.ids]
    with ThreadPoolExecutor(a.jobs) as ex:
        for f in [ex.submit(one, did, k) for did, k in jobs]:
            f.result()
    print(f"總花費 US${spent[0]:.4f}")


if __name__ == "__main__":
    main()
