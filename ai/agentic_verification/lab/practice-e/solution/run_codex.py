"""練習 E 參考解答：用 codex exec 當第二個 reviewer。和 Ch 34 的 run_reviewer.py 同一份 prompt、同一個 scratch 結構、
同一個輸出格式（score.py 兩種都讀得懂）。不會花美元（ChatGPT 登入），但會用掉 ChatGPT 方案的額度，而且會寫 ~/.codex。

用法（先 source env.sh；scratch 一定要在 repo 外）：
  python run_codex.py <基準資料夾> <scratch 根目錄> <凍結輸出資料夾> d01 d02 ... [--k 2] [--model gpt-6.2-sol]
                      [--effort medium] [--jobs 3] [--timeout 600]
每次呼叫：
  1. Ch 34 的 mkrepo.sh 在 <scratch>/<dNN>-k<k>/ 建全新的 repo（base..pr）；score.py --scratch-root=<scratch> 靠這個結構稽核
  2. prompt = Ch 34 的 build_prompt（和 claude 一字不差），從 stdin 給
  3. codex exec：--ignore-user-config（不載入使用者的 config.toml）、--ignore-rules、--ephemeral（不留 session 檔）、
     -s read-only（沙箱擋寫入，不擋讀取——所以事後要稽核）、--output-schema（Ch 34 的 schema.json）、--json（JSONL 事件）
  4. 環境變數只留最小集合：PATH 不含課程的 .toolchain（venv 路徑含課程名稱，是線索外洩，見 BIBLE §4）
  5. JSONL 原樣存 events.jsonl；-o 的最後訊息解析成 review.json；usage.tsv 記 token 數（不叫 meta.tsv：
     score.py 會把 meta.tsv 的 cost_usd 當成美元加總）
"""

import argparse
import datetime
import json
import os
import pathlib
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

LAB = pathlib.Path(os.environ["AV_TC"]).parent / "lab"   # 先 source lab/env.sh；這支檔案複製到哪裡都能跑
BENCH_TOOLS = LAB / "ch34" / "bench"
sys.dont_write_bytecode = True
sys.path.insert(0, str(BENCH_TOOLS))
from run_reviewer import build_prompt, sha  # noqa: E402

COLS = ["run", "start_utc", "prompt_sha", "rubric_sha", "model_flag", "effort", "input_tokens", "cached_input_tokens",
        "output_tokens", "reasoning_output_tokens", "duration_ms", "n_commands", "item_types", "parsed", "exit"]


def clean_env() -> dict[str, str]:
    home = os.environ["HOME"]
    return {"HOME": home, "PATH": f"{home}/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8",
            "TERM": "dumb", "NO_COLOR": "1"}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("bench"); ap.add_argument("scratch"); ap.add_argument("out"); ap.add_argument("ids", nargs="+")
    ap.add_argument("--k", type=int, default=1); ap.add_argument("--model", default="gpt-6.2-sol")
    ap.add_argument("--effort", default="medium"); ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=600)
    a = ap.parse_args()
    bench, scratch, out = pathlib.Path(a.bench).resolve(), pathlib.Path(a.scratch).resolve(), pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    scratch.mkdir(parents=True, exist_ok=True)
    rubric_sha = sha((BENCH_TOOLS / "rubric.md").read_text())
    lock = threading.Lock()
    if not (out / "usage.tsv").exists():
        (out / "usage.tsv").write_text("\t".join(COLS) + "\n")

    def one(did: str, k: int) -> None:
        name = f"{did}-k{k}"
        repo = scratch / name
        subprocess.run(["bash", str(BENCH_TOOLS / "mkrepo.sh"), str(bench), did, str(repo)], check=True, capture_output=True)
        prompt = build_prompt(bench, did)
        last = scratch / f"{name}.last.json"          # -o 寫在受審 repo 之外
        cmd = ["codex", "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "-s", "read-only",
               "-m", a.model, "-c", f'model_reasoning_effort="{a.effort}"',
               "--output-schema", str(BENCH_TOOLS / "schema.json"),
               "-C", str(repo), "--json", "-o", str(last), "-"]
        t0 = datetime.datetime.now(datetime.timezone.utc)
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                env=clean_env(), cwd=repo)
        print(f"{name} 啟動 pid {proc.pid}", flush=True)
        try:
            stdout, stderr = proc.communicate(prompt, timeout=a.timeout)
        except subprocess.TimeoutExpired:
            proc.kill()                                  # 只殺自己啟動的那一個 PID
            stdout, stderr = proc.communicate()
        ms = int((datetime.datetime.now(datetime.timezone.utc) - t0).total_seconds() * 1000)
        d = out / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "events.jsonl").write_text(stdout)
        events = [json.loads(l) for l in stdout.splitlines() if l.startswith("{")]
        try:
            review = json.loads(last.read_text())
        except (OSError, json.JSONDecodeError):
            review = None
        (d / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n")
        usage = next((e["usage"] for e in reversed(events) if e.get("type") == "turn.completed"), {})
        items = [e["item"] for e in events if e.get("type") == "item.completed"]
        types = sorted({it.get("type", "?") for it in items})
        row = [name, t0.strftime("%Y-%m-%dT%H:%M:%SZ"), sha(prompt), rubric_sha, a.model, a.effort,
               *(str(usage.get(f, "")) for f in ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens")),
               str(ms), str(sum(it.get("type") == "command_execution" for it in items)), ",".join(types),
               "ok" if review is not None else "unparsed", str(proc.returncode)]
        with lock:
            with open(out / "usage.tsv", "a") as f:
                f.write("\t".join(row) + "\n")
            print(f"{name}  in {usage.get('input_tokens')} out {usage.get('output_tokens')}  {types}  "
                  f"{'ok' if review is not None else 'unparsed'}  exit {proc.returncode}"
                  + (f"  stderr: {stderr.strip()[-200:]}" if proc.returncode else ""), flush=True)

    jobs = [(did, k) for k in range(1, a.k + 1) for did in a.ids]
    with ThreadPoolExecutor(a.jobs) as ex:
        for f in [ex.submit(one, did, k) for did, k in jobs]:
            f.result()


if __name__ == "__main__":
    main()
