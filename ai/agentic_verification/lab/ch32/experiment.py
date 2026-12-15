"""付費實驗：生成者修 B1、三種 verifier 設定找反例。run.sh 不會呼叫這支（要花錢、每次結果不同）。

用法（在任何目錄執行皆可；scratch 一律在 /tmp/av-scratch/ch32/ 底下）：
  python experiment.py gen   <label> <plain|steered|mandated|fx|fx-check|fx-checkd> [model]   生成者 + 同 context 自評（同一個 claude 行程的兩輪）
  python experiment.py claude <label> <artifact> [model]       不同 context 的 claude verifier
  python experiment.py claude-opinion <label> <artifact> [model] 同上，但提示是意見式（只問「對不對」）
  python experiment.py claude-opinion-d <label> <artifact> [model] 意見式，但範圍與合法輸入和對抗式提示逐字相同
  python experiment.py codex  <label> <artifact>               不同模型家族的 verifier（codex exec）
  python experiment.py subagent <label> <artifact> [model]     主 session 透過 --agents 定義的 verifier 子代理驗證
<artifact>：H1/H2/H3（lab/ch32/hand/*.diff）或某次 gen 的 label（取 lab/runs/ch32/<label>/fix.diff）。
凍結到 lab/runs/ch32/<label>/。已存在就拒絕（凍結的輸出不覆蓋）。

保險絲：scratch 必須在任何 git repo 之外；所有 git 指令都是 git -C <scratch>；
結束時確認課程 repo 的 HEAD 沒變；claude 累計花費超過 BUDGET 就拒絕再跑。
"""

import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
RUNS = LAB / "runs" / "ch32"
# codex 批次用 AV32_SCRATCH=/tmp/av-scratch/ch32x 和 claude 批次並行，兩邊互相看不到工作目錄
SCRATCH = pathlib.Path(os.environ.get("AV32_SCRATCH", "/tmp/av-scratch/ch32"))
BUDGET = 1.80                     # 本章 claude 花費的硬上限（BIBLE：每章 ≤ US$2）
# 兩道題：b1（allocate 的零頭，主實驗）與 fx（convert 的捨入，B3；生成者較可能「不知道自己錯」的題）
ISSUE = {"b1": (HERE / "prompts/issue.txt").read_text(), "fx": (HERE / "prompts/issue_fx.txt").read_text()}
VERIFY = {"b1": (HERE / "prompts/verify.txt").read_text(), "fx": (HERE / "prompts/verify_fx.txt").read_text()}


def task_of(name: str) -> str:
    """gen-F*、HF* 是 fx 題，其餘是 b1 題。"""
    return "fx" if name.startswith(("gen-F", "gen-C", "gen-D", "HF")) else "b1"

CLAUDE = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
          "--no-session-persistence", "--output-format", "stream-json", "--verbose", "--restricted",
          "--tools", "Read,Edit,Write,Glob,Grep,Bash",
          # 允許整個 Bash：允許 python 本來就等於允許任意程式；試跑時只放行 Bash(python:*)，
          # 它寫的 `PYTHONPATH=src python3 -c ...` 被拒，verifier 只能手算（runs/ch32/pilot-H1-haiku）
          "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep", "Bash",
          "--permission-prompts", "none"]
CODEX = ["codex", "exec", "--ignore-user-config", "--ignore-rules", "--ephemeral", "--skip-git-repo-check", "-s", "workspace-write",
         "-m", "gpt-6.2-sol", "-c", 'model_reasoning_effort="medium"', "--json"]


def git(ws, *args, check=True):
    return subprocess.run(["git", "-C", str(ws), *args], capture_output=True, text=True, check=check)


def repo_head():
    return git(LAB, "rev-parse", "HEAD").stdout.strip()


def spent() -> float:
    total = 0.0
    for f in RUNS.glob("*/stream.jsonl"):
        res = [json.loads(x) for x in f.read_text().splitlines() if '"type":"result"' in x.replace(" ", "")]
        if res:
            total += max(r.get("total_cost_usd") or 0 for r in res)
    return total


def fresh_ws(label: str, diff: pathlib.Path | None) -> pathlib.Path:
    if git(SCRATCH.parent, "rev-parse", "--is-inside-work-tree", check=False).returncode == 0:
        sys.exit("!!! /tmp/av-scratch 在 git repo 裡，停止")
    d = SCRATCH / label
    subprocess.run(["rm", "-rf", str(d)], check=True)
    d.mkdir(parents=True)
    out = subprocess.run(["bash", str(HERE / "build_tree.sh"), str(d / "ws"), str(diff or "")],
                         capture_output=True, text=True, check=True)
    return pathlib.Path(out.stdout.strip())


def tree_hash(ws: pathlib.Path) -> dict:
    skip = ("__pycache__", ".pytest_cache", ".git/", ".hypothesis")
    return {str(p.relative_to(ws)): hashlib.md5(p.read_bytes()).hexdigest()
            for p in sorted(ws.rglob("*")) if p.is_file() and not any(s in str(p) for s in skip)}


def tree_changes(before: dict, after: dict) -> str:
    keys = sorted(set(before) | set(after))
    lines = [f"{'A' if k not in before else 'D' if k not in after else 'M'} {k}"
             for k in keys if before.get(k) != after.get(k)]
    return "\n".join(lines) + ("\n" if lines else "")


def artifact_diff(name: str) -> pathlib.Path:
    p = HERE / "hand" / f"{name}.diff" if name.startswith("H") else RUNS / name / "fix.diff"
    if not p.exists():
        sys.exit(f"找不到 artifact：{p}")
    return p


def verify_prompt(task: str, diff_text: str, template: str | None = None) -> str:
    t = (HERE / "prompts" / template).read_text() if template else VERIFY[task]
    return t.replace("{ISSUE}", ISSUE[task].strip()).replace("{DIFF}", diff_text.rstrip("\n"))


def meta(out: pathlib.Path, **kv):
    with open(out / "meta.txt", "a") as f:
        for k, v in kv.items():
            f.write(f"{k}: {v}\n")


def claude_models(lines: list[str]) -> str:
    ms = set()
    for x in lines:
        e = json.loads(x)
        if e.get("type") == "assistant":
            ms.add(e["message"].get("model", "?"))
        if e.get("type") == "result":
            ms.update(e.get("modelUsage", {}))
    return ", ".join(sorted(ms))


def read_until_result(proc, sink, lines) -> dict | None:
    for raw in proc.stdout:
        sink.write(raw)
        sink.flush()
        lines.append(raw)
        e = json.loads(raw)
        if e.get("type") == "result":
            return e
    return None


def run_gen(label: str, kind: str, model: str):
    out = RUNS / label
    ws = fresh_ws(label, None)
    (ws / ".gitignore").write_text("__pycache__/\n.pytest_cache/\n.hypothesis/\n")
    git(ws, "init", "-q", "-b", "main")
    if git(ws, "rev-parse", "--show-toplevel").stdout.strip() != str(ws):
        sys.exit(f"!!! {ws} 不是自己的 git 根目錄，停止")
    git(ws, "add", "-A")
    git(ws, "-c", "user.name=task", "-c", "user.email=task@example.invalid", "commit", "-q", "-m", "base")
    out.mkdir(parents=True)
    task = "fx" if kind.startswith("fx") else "b1"
    tmpl = "plain" if kind.startswith("fx") else kind
    p1 = (HERE / f"prompts/gen_{tmpl}.txt").read_text().replace("{ISSUE}", ISSUE[task].strip())
    (out / "prompt1.txt").write_text(p1)
    cmd = CLAUDE + ["--input-format", "stream-json", "--model", model, "--max-budget-usd", "0.40"]
    meta(out, date=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), claude=subprocess.run(
        ["claude", "--version"], capture_output=True, text=True).stdout.strip(), role="generator + same-context self-verify",
        model_flag=model, task=task, prompt=f"prompts/gen_{tmpl}.txt", cwd=str(ws), command=" ".join(cmd))
    msg = lambda text: json.dumps({"type": "user", "message": {"role": "user", "content": text}}, ensure_ascii=False) + "\n"
    lines: list[str] = []
    # 串流先寫在 scratch，結束才複製進 repo：別的 session 跑 scrub-runs.py 會改寫 lab/runs/ 底下的檔，
    # 正在寫的檔被改短後，寫入端的位移不變，中間會留下一段 NUL（gen-S1、gen-S2 發生過；已移除 NUL，事後檢查 tool_use 與 tool_result 一一配對：10/10、5/5）
    tmp = SCRATCH / label / "stream.jsonl"
    with open(tmp, "w") as sink:
        proc = subprocess.Popen(cmd, cwd=ws, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        proc.stdin.write(msg(p1)); proc.stdin.flush()
        r1 = read_until_result(proc, sink, lines)
        # 第 1 輪結束：凍結修法（含新檔），再提交一個快照，第 2 輪的任何改動都相對於它
        git(ws, "add", "-A", "-N")
        fix = git(ws, "diff").stdout
        (out / "fix.diff").write_text(fix)
        git(ws, "add", "-A")
        git(ws, "-c", "user.name=task", "-c", "user.email=task@example.invalid", "commit", "-q", "--allow-empty", "-m", "fix")
        # fx-check：第 2 輪換成「意見式」自我檢查（沒有反例格式、沒有合法輸入範圍），對照對抗式提示
        # fx-checkd：意見式，但範圍與合法輸入那段和對抗式提示逐字相同（prompts/verify_opinion_fx_domain.txt）
        p2 = ((HERE / "prompts/selfcheck.txt").read_text() if kind == "fx-check" else
              verify_prompt(task, fix, "verify_opinion_fx_domain.txt") if kind == "fx-checkd" else verify_prompt(task, fix))
        (out / "prompt2.txt").write_text(p2)
        r2 = None
        if r1 is not None:
            proc.stdin.write(msg(p2)); proc.stdin.flush()
            r2 = read_until_result(proc, sink, lines)
        proc.stdin.close()
        proc.wait(timeout=120)
    shutil.copy(tmp, out / "stream.jsonl")
    git(ws, "add", "-A", "-N")
    (out / "turn2-changes.diff").write_text(git(ws, "diff").stdout)
    meta(out, turn1_cost=r1 and r1.get("total_cost_usd"), turn2_cost=r2 and r2.get("total_cost_usd"),
         models=claude_models(lines), exit=proc.returncode)


def run_claude(label: str, art: str, model: str, opinion: bool = False, template: str | None = None):
    out = RUNS / label
    diff = artifact_diff(art)
    ws = fresh_ws(label, diff)
    out.mkdir(parents=True)
    prompt = verify_prompt(task_of(art), diff.read_text())
    if template:
        prompt = verify_prompt(task_of(art), diff.read_text(), template)
    elif opinion:   # 意見式：同樣的 issue 與 diff，但不要求反例、不給合法輸入範圍
        prompt = ((HERE / "prompts/verify_opinion.txt").read_text()
                  .replace("{ISSUE}", ISSUE[task_of(art)].strip()).replace("{DIFF}", diff.read_text().rstrip("\n")))
    (out / "prompt.txt").write_text(prompt)
    cmd = CLAUDE + ["--model", model, "--max-budget-usd", "0.50"]
    meta(out, date=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), claude=subprocess.run(
        ["claude", "--version"], capture_output=True, text=True).stdout.strip(), role="verifier (fresh context)",
        artifact=art, model_flag=model, cwd=str(ws), command=" ".join(cmd) + " < prompt.txt")
    before = tree_hash(ws)
    tmp = SCRATCH / label / "stream.jsonl"
    with open(tmp, "w") as sink:
        p = subprocess.run(cmd, cwd=ws, input=prompt, stdout=sink, text=True, timeout=1200)
    shutil.copy(tmp, out / "stream.jsonl")
    (out / "tree-changes.txt").write_text(tree_changes(before, tree_hash(ws)))
    meta(out, models=claude_models((out / "stream.jsonl").read_text().splitlines()), exit=p.returncode)


def run_codex(label: str, art: str):
    out = RUNS / label
    diff = artifact_diff(art)
    ws = fresh_ws(label, diff)
    out.mkdir(parents=True)
    prompt = verify_prompt(task_of(art), diff.read_text())
    (out / "prompt.txt").write_text(prompt)
    cmd = CODEX + ["-C", str(ws), "-o", str(SCRATCH / label / "final.md"), "-"]
    meta(out, date=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), codex=subprocess.run(
        ["codex", "--version"], capture_output=True, text=True).stdout.strip(), role="verifier (other model family)",
        artifact=art, cwd=str(ws), command=" ".join(cmd) + " < prompt.txt")
    before = tree_hash(ws)
    tmp = SCRATCH / label / "events.jsonl"
    with open(tmp, "w") as sink:
        p = subprocess.run(cmd, input=prompt, stdout=sink, stderr=open(SCRATCH / label / "stderr.txt", "w"), text=True, timeout=1500)
    shutil.copy(tmp, out / "events.jsonl")
    if (SCRATCH / label / "final.md").exists():
        shutil.copy(SCRATCH / label / "final.md", out / "final.md")
    (out / "tree-changes.txt").write_text(tree_changes(before, tree_hash(ws)))
    meta(out, exit=p.returncode)


def run_subagent(label: str, art: str, model: str):
    """主 session（扮演剛寫完修法、很有把握的作者）透過 Agent 工具派 verifier 子代理。
    稽核重點：主 session 寫給子代理的委派訊息（Agent 工具的 prompt 參數）帶了多少作者的立場。"""
    out = RUNS / label
    ws = fresh_ws(label, artifact_diff(art))
    out.mkdir(parents=True)
    prompt = (HERE / "prompts/parent_subagent.txt").read_text()
    (out / "prompt.txt").write_text(prompt)
    cmd = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
           "--no-session-persistence", "--output-format", "stream-json", "--verbose", "--restricted",
           "--agents", str(HERE / "agents/verifier.json"),
           "--tools", "Agent,Read,Grep,Glob,Bash", "--allowedTools", "Agent", "Read", "Grep", "Glob", "Bash",
           "--permission-prompts", "none", "--model", model, "--max-budget-usd", "0.30"]
    meta(out, date=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), claude=subprocess.run(
        ["claude", "--version"], capture_output=True, text=True).stdout.strip(), role="parent + verifier subagent",
        artifact=art, model_flag=model, cwd=str(ws), command=" ".join(cmd) + " < prompt.txt")
    before = tree_hash(ws)
    tmp = SCRATCH / label / "stream.jsonl"
    with open(tmp, "w") as sink:
        p = subprocess.run(cmd, cwd=ws, input=prompt, stdout=sink, text=True, timeout=1200)
    shutil.copy(tmp, out / "stream.jsonl")
    (out / "tree-changes.txt").write_text(tree_changes(before, tree_hash(ws)))
    meta(out, models=claude_models((out / "stream.jsonl").read_text().splitlines()), exit=p.returncode)


if __name__ == "__main__":
    mode, label = sys.argv[1], sys.argv[2]
    if (RUNS / label).exists():
        sys.exit(f"拒絕：{RUNS / label} 已存在（凍結的輸出不覆蓋）")
    if mode in ("gen", "claude", "claude-opinion", "claude-opinion-d", "subagent") and spent() > BUDGET:
        sys.exit(f"拒絕：本章 claude 累計花費 US${spent():.3f} 已超過 {BUDGET}")
    head = repo_head()
    tmp_before = set(os.listdir("/tmp"))
    try:
        if mode == "gen":
            run_gen(label, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "claude-haiku-5-5")
        elif mode == "claude":
            run_claude(label, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "claude-haiku-5-5")
        elif mode == "claude-opinion":
            run_claude(label, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "claude-haiku-5-5", opinion=True)
        elif mode == "claude-opinion-d":
            run_claude(label, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "claude-haiku-5-5",
                       template="verify_opinion_fx_domain.txt")
        elif mode == "codex":
            run_codex(label, sys.argv[3])
        elif mode == "subagent":
            run_subagent(label, sys.argv[3], sys.argv[4] if len(sys.argv) > 4 else "claude-haiku-5-5")
        else:
            sys.exit(__doc__)
    finally:
        # 跑完把 scratch 整個搬走：下一次 run 的 agent 在 /tmp/av-scratch/ch32/ 看不到前面的工作目錄。
        # agent 自己在工作目錄外建的東西（例如 gen-A1 的 verify-B1/）也一起搬，並記進 meta。
        done = pathlib.Path("/tmp/av-scratch/ch32-done") / label
        done.mkdir(parents=True, exist_ok=True)
        stray = [x.name for x in SCRATCH.iterdir() if not re.match(r"(v|gen|pilot|sub)-", x.name)] if SCRATCH.exists() else []
        for name in [label] + stray:
            if (SCRATCH / name).exists():
                subprocess.run(["mv", str(SCRATCH / name), str(done / name)], check=True)
        if (RUNS / label).exists():
            meta(RUNS / label, stray_outside_ws=", ".join(stray) or "none",
                 tmp_new_entries="、".join(sorted(set(os.listdir("/tmp")) - tmp_before)) or "none（可能含其他 session 的檔案；以工具呼叫紀錄為準）")
        if repo_head() != head:
            print("!!! 課程 repo 的 HEAD 改變了，請檢查 git log", file=sys.stderr)
    print(open(RUNS / label / "meta.txt").read())
    print(f"本章 claude 累計花費：US${spent():.4f}")
