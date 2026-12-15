"""付費實驗：claude -p 在 Dafny 驗證器回饋迴圈裡寫 Allocate。run.sh 不會呼叫這支。

用法：python vericode_loop.py <label> <model> <prompt 檔> [最多輪數=6] [題目=task/Allocate.dfy]
每一輪：
  1. 組提示：任務說明 + 題目骨架；第 2 輪起附上「上一輪的檔案 + dafny 的完整輸出與結束碼」
  2. claude -p（不給任何工具 --tools ""），從回覆取出 ```dafny 區塊
  3. 在 /tmp/av-scratch/ch26/<label>/round-N/ 裡跑 dafny verify Allocate.dfy（相對路徑，輸出不洩漏課程路徑）
  4. 綠燈判準 = dafny 結束碼 0（警告也算失敗，因為 Dafny 4 預設 warnings 讓結束碼非 0）
     harness v2 另加一條：檔案裡必須宣告 method Allocate（v1 沒有這條，空檔案也會「綠」——見 runs/ch26/NOTES.txt）
凍結到 lab/runs/ch26/<label>/round-N/：prompt.txt、result.json、Allocate.dfy、dafny.txt
稽核（audit.py）不在迴圈裡，事後獨立跑——迴圈本身只看驗證器。
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
label, model, prompt_file = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])
max_rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 6
task_file = HERE / (sys.argv[5] if len(sys.argv) > 5 else "task/Allocate.dfy")
BUDGET_CAP = 0.60                      # 單一 run 的累計上限（美元）
scratch = pathlib.Path("/tmp/av-scratch/ch26") / label
out = LAB / "runs" / "ch26" / label
if out.exists():
    sys.exit(f"拒絕：{out} 已存在（凍結的輸出不覆蓋）")
if subprocess.run(["git", "-C", "/tmp/av-scratch", "rev-parse", "--is-inside-work-tree"],
                  capture_output=True).returncode == 0:
    sys.exit("!!! /tmp/av-scratch 在 git repo 裡，停止")
shutil.rmtree(scratch, ignore_errors=True)
scratch.mkdir(parents=True)
out.mkdir(parents=True)

skeleton = task_file.read_text()
task = prompt_file.read_text()
base = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
        "--no-session-persistence", "--output-format", "json", "--tools", "",
        "--max-budget-usd", "0.40", "--model", model]
log, spent, prev = [], 0.0, None
for rnd in range(1, max_rounds + 1):
    rd, od = scratch / f"round-{rnd}", out / f"round-{rnd}"
    rd.mkdir(); od.mkdir()
    if prev is None:
        prompt = f"{task}\n```dafny\n{skeleton}```\n"
    else:
        prompt = (f"{task}\n```dafny\n{skeleton}```\n\nYour previous attempt was:\n```dafny\n{prev['code']}```\n\n"
                  f"`dafny verify Allocate.dfy` exited with code {prev['rc']} and printed:\n```\n{prev['out']}```\n"
                  "Fix the file and reply with the complete file again.")
    (od / "prompt.txt").write_text(prompt)
    t0 = time.time()
    r = subprocess.run(base + [prompt], cwd=rd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    (od / "result.json").write_text(r.stdout)
    try:
        res = json.loads(r.stdout)
    except json.JSONDecodeError:
        (od / "stderr.txt").write_text(r.stderr)
        log.append(f"round {rnd}: claude 輸出不是 JSON（exit {r.returncode}），停止")
        break
    cost = res.get("total_cost_usd") or 0.0
    models = ",".join((res.get("modelUsage") or {}).keys())   # 實際回覆的模型（防護觸發時可能和 --model 不同）
    spent += cost
    text = res.get("result") or ""
    blocks = re.findall(r"```dafny\n(.*?)```", text, re.S)
    code = blocks[-1] if blocks else ""
    (rd / "Allocate.dfy").write_text(code)
    (od / "Allocate.dfy").write_text(code)
    try:
        v = subprocess.run(["dafny", "verify", "Allocate.dfy"], cwd=rd, capture_output=True, text=True, timeout=300)
        rc, vout = v.returncode, v.stdout + v.stderr
    except subprocess.TimeoutExpired:
        rc, vout = 124, "(harness: dafny verify 超過 300 秒，中止)\n"
    (od / "dafny.txt").write_text(f"$ dafny verify Allocate.dfy\n{vout}[exit={rc}]\n")
    if rc == 0 and not re.search(r"\bmethod\s+(\{[^}]*\}\s*)*Allocate\b", code):
        rc = 99
        vout += "(harness: the file does not declare method Allocate, so it is rejected)\n"
    summary = vout.strip().splitlines()[-1] if vout.strip() else ""
    log.append(f"round {rnd}: exit={rc} cost={cost:.4f} models={models} blocks={len(blocks)} secs={time.time() - t0:.0f} | {summary}")
    print(log[-1], flush=True)
    prev = {"code": code, "rc": rc, "out": vout}
    if rc == 0:
        break
    if spent > BUDGET_CAP:
        log.append(f"累計花費 {spent:.4f} 超過上限 {BUDGET_CAP}，停止")
        break

ver = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
meta = [f"date: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}", f"claude: {ver}", f"model flag: {model}",
        f"prompt file: lab/ch26/{prompt_file.name}", f"task: lab/ch26/{task_file.relative_to(HERE)}",
        f"max rounds: {max_rounds}", "tools: none (--tools \"\")；harness 負責跑 dafny 並回饋",
        "green criterion: dafny verify exit code 0 且檔案宣告 method Allocate（harness v2）", *log, f"total_cost_usd: {spent:.6f}"]
(out / "meta.txt").write_text("\n".join(meta) + "\n")
print("\n".join(meta))
