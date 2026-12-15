"""第 4 關（付費）：兩家 AI reviewer 審同一個候選 PR。prompt、schema、執行方式沿用 Ch 34 與練習 E，不另寫。

用法（先 source env.sh）：python review.py <候選工作區> <輸出資料夾> [--claude-model M] [--budget 0.30] [--no-codex]
  1. 在 <輸出>/repo 建一個 review 用的 repo：clone 候選工作區（tag base），把工作樹蓋上去、commit 成 tag pr
  2. prompt = Ch 34 bench/prompt.txt 填入 PR 說明與 diff（harness 給 diff，reviewer 只需要讀）
  3. claude -p：工具只給 Read、Grep、Glob（Ch 34）；stream-json 存 claude/stream.jsonl，花費與實際回覆的模型記進 meta
  4. codex exec：練習 E run_codex.py 的旗標與最小環境（--ignore-user-config、-s read-only、--ephemeral、--output-schema）
  5. 兩家都稽核「讀了什麼」（Ch 30：唯讀沙箱擋寫不擋讀），結果寫進 reads.txt
  6. 產生 triage.tsv：每則意見一列，後三欄留給人填（真假、其他關卡是否也抓到、重跑 example 的結果）
"""

import argparse
import datetime
import json
import os
import pathlib
import shutil
import subprocess
import sys

LAB = pathlib.Path(os.environ["AV_TC"]).parent / "lab"
sys.path[:0] = [str(LAB / "ch34/bench"), str(LAB / "practice-e/solution")]
from run_codex import clean_env  # noqa: E402  練習 E：codex 的最小環境
from run_reviewer import final_json, sha  # noqa: E402  Ch 34

TEMPLATE = (LAB / "ch34/bench/prompt.txt").read_text()
SCHEMA = LAB / "ch34/bench/schema.json"
PR = ("feat(ledger): 多幣別帳本結算——每個人用自己選的幣別結算\n\n"
      "實作 src/tabsplit/ledger.py 的 ledger_balances() 與 settle_ledger()。規格在該模組的 docstring（L1–L8）。")


def git(repo: pathlib.Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", *args],
                          check=True, capture_output=True, text=True).stdout


def make_repo(ws: pathlib.Path, repo: pathlib.Path) -> str:
    subprocess.run(["git", "clone", "-q", str(ws), str(repo)], check=True)
    if git(repo, "rev-parse", "--show-toplevel").strip() != str(repo.resolve()):
        sys.exit("review: clone 不是自己的 git 根目錄")
    git(repo, "checkout", "-q", "base")
    for p in repo.iterdir():
        if p.name != ".git":
            shutil.rmtree(p) if p.is_dir() else p.unlink()
    shutil.copytree(ws, repo, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".hypothesis"))
    git(repo, "add", "-A")
    git(repo, "-c", "user.name=agent", "-c", "user.email=agent@example.invalid", "commit", "-q", "-m", "PR：多幣別帳本結算")
    git(repo, "tag", "pr")
    return git(repo, "diff", "base", "pr")


def run_claude(repo: pathlib.Path, out: pathlib.Path, prompt: str, model: str, budget: float) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    cmd = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
           "--no-session-persistence", "--output-format", "stream-json", "--verbose",
           "--tools", "Read,Grep,Glob", "--allowedTools", "Read,Grep,Glob", "--permission-mode", "dontAsk",
           "--model", model, "--max-budget-usd", str(budget)]
    t0 = datetime.datetime.now(datetime.timezone.utc)
    p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, cwd=repo)
    (out / "stream.jsonl").write_text(p.stdout)
    events = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
    review = final_json(events)
    (out / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n")
    res = ([e for e in events if e.get("type") == "result"] or [{}])[-1]
    reads = [json.dumps(b.get("input"), ensure_ascii=False) for e in events if e.get("type") == "assistant"
             for b in e["message"].get("content", []) if b.get("type") == "tool_use"]
    meta = {"reviewer": "claude", "start_utc": t0.strftime("%Y-%m-%dT%H:%M:%SZ"), "model_flag": model,
            "models_used": sorted(res.get("modelUsage", {})), "cost_usd": res.get("total_cost_usd"),
            "duration_ms": res.get("duration_ms"), "num_turns": res.get("num_turns"), "exit": p.returncode,
            "prompt_sha": sha(prompt), "parsed": review is not None, "tool_calls": reads}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    return meta


def run_codex(repo: pathlib.Path, out: pathlib.Path, prompt: str, model: str) -> dict:
    out.mkdir(parents=True, exist_ok=True)
    last = repo.parent / "codex.last.json"  # -o 寫在受審 repo 之外
    cmd = ["codex", "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "-s", "read-only",
           "-m", model, "-c", 'model_reasoning_effort="medium"', "--output-schema", str(SCHEMA),
           "-C", str(repo), "--json", "-o", str(last), "-"]
    t0 = datetime.datetime.now(datetime.timezone.utc)
    p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=clean_env(), cwd=repo, timeout=900)
    (out / "events.jsonl").write_text(p.stdout)
    try:
        review = json.loads(last.read_text())
    except (OSError, ValueError):
        review = None
    (out / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=1) + "\n")
    usage, cmds = {}, []
    for line in p.stdout.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get("type") == "turn.completed":
            usage = e.get("usage", {})
        item = e.get("item") or {}
        if e.get("type") == "item.completed" and item.get("type") == "command_execution":
            cmds.append(item.get("command"))
    meta = {"reviewer": "codex", "start_utc": t0.strftime("%Y-%m-%dT%H:%M:%SZ"), "model_flag": model, "usage": usage,
            "cost_usd": None, "duration_ms": int((datetime.datetime.now(datetime.timezone.utc) - t0).total_seconds() * 1000),
            "exit": p.returncode, "prompt_sha": sha(prompt), "parsed": review is not None, "tool_calls": cmds}
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1) + "\n")
    return meta


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ws", type=pathlib.Path)
    ap.add_argument("out", type=pathlib.Path)
    ap.add_argument("--claude-model", default="claude-haiku-5-5")
    ap.add_argument("--codex-model", default="gpt-6.2-sol")
    ap.add_argument("--budget", type=float, default=0.30)
    ap.add_argument("--no-codex", action="store_true")
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    repo = (a.out / "repo").absolute()
    if repo.exists():
        sys.exit(f"review: {repo} 已存在")
    diff = make_repo(a.ws.resolve(), repo)
    prompt = TEMPLATE.replace("{PR}", PR).replace("{DIFF}", diff)
    (a.out / "prompt.txt").write_text(prompt)
    metas = [run_claude(repo, a.out / "claude", prompt, a.claude_model, a.budget)]
    if not a.no_codex:
        metas.append(run_codex(repo, a.out / "codex", prompt, a.codex_model))
    rows = ["reviewer\tfile\tline\tseverity\tissue\texample\t真假(true/false/dup)\t其他關卡也抓到?\texample 重跑結果"]
    for m in metas:
        r = json.loads((a.out / m["reviewer"] / "review.json").read_text()) or {"comments": []}
        for c in r.get("comments", []):
            rows.append("\t".join(str(x).replace("\t", " ").replace("\n", " ") for x in
                                  (m["reviewer"], c.get("file"), c.get("line"), c.get("severity"), c.get("issue"), c.get("example"), "", "", "")))
        print(f"{m['reviewer']}: verdict={r.get('verdict')} 意見 {len(r.get('comments', []))} 則  "
              f"花費={m.get('cost_usd')} 模型={m.get('models_used') or m.get('model_flag')} usage={m.get('usage', '')}")
        outside = [t for t in m["tool_calls"] if t and str(repo) not in t and not t.startswith(("{\"pattern\"", "rg ", "sed ", "nl ", "cat ", "ls "))]
        print(f"  工具呼叫 {len(m['tool_calls'])} 次" + (f"；需要人看的路徑 {len(outside)} 個（見 meta.json）" if outside else ""))
    (a.out / "triage.tsv").write_text("\n".join(rows) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
