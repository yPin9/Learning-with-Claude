"""練習 D 的 vericoding 迴圈：Ch 26 vericode_loop.py 的延伸版。付費實驗，run.sh 不會呼叫這支。

用法：python loop.py <label> <model> <規格資料夾> [最多輪數=6]
  <規格資料夾> 裡要有 Spec.dfy（例：lab/practice-d/solution 或你自己的工作資料夾）
  輸出凍結到 lab/runs/practice-d/<label>/（已存在就拒絕，不覆蓋）

和 Ch 26 版本的差別（Ch 26「進階」那份硬化清單，這裡做成程式）：
  1. 規格鎖在另一個檔案：agent 只交 Allocate.dfy，Spec.dfy 每輪由 harness 從規格資料夾重新放進去，
     agent 看得到、改不到（它交回的東西裡就算有 Spec.dfy 的內容也不會被採用）
  2. 綠燈 = dafny verify 結束碼 0 且 audit_pd.py impl 為 clean（重用 Ch 26 audit.py：禁用構造、無本體宣告、
     Allocate 標頭逐字相同；外加只准 include "Spec.dfy"、不准重新定義 Sum/Pre/Post）。
     標頭比對同時保證 method Allocate 存在——空檔案或片段不會變綠（Ch 26 harness v1 的洞）
  3. 稽核在迴圈裡：稽核不過的那一輪，稽核結果和 dafny 輸出一起貼回去
  4. 「規格不可滿足」是合法的結束狀態：回覆裡有一行以 SPEC-UNSATISFIABLE: 開頭，迴圈就停，交給人
  5. agent 沒有任何工具（--tools ""），驗證器由 harness 跑（Ch 27：權限規則擋掉複合指令，agent 常跑不到驗證器）
每一輪凍結 prompt.txt、result.json、Allocate.dfy、dafny.txt、audit.txt；meta.txt 記錄實際回覆的模型與花費。
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True     # 不在 lab/ch26/ 留下 __pycache__（python -I 會忽略 PYTHONDONTWRITEBYTECODE）
import time

HERE = pathlib.Path(__file__).resolve().parent
PD = HERE.parent
LAB = PD.parent
label, model, spec_dir = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]).resolve()
max_rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 6
BUDGET_CAP = 0.60                                  # 單一 run 的累計上限（美元）
scratch = pathlib.Path("/tmp/av-scratch/practice-d") / label
out = LAB / "runs" / "practice-d" / label
if out.exists():
    sys.exit(f"拒絕：{out} 已存在（凍結的輸出不覆蓋）")
if subprocess.run(["git", "-C", "/tmp/av-scratch", "rev-parse", "--is-inside-work-tree"],
                  capture_output=True).returncode == 0:
    sys.exit("!!! /tmp/av-scratch 在 git repo 裡，停止")
course_head = subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
shutil.rmtree(scratch, ignore_errors=True)
scratch.mkdir(parents=True)
out.mkdir(parents=True)

sys.path.insert(0, str(LAB / "ch26"))
import audit  # noqa: E402  lab/ch26/audit.py：借用它的 strip_comments


def neutral(path: pathlib.Path) -> str:
    """拿掉註解（註解裡有課程脈絡，給受測 agent 的檔案要中性），語意不變。"""
    lines = [x.rstrip() for x in audit.strip_comments(path.read_text()).splitlines()]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"


spec = neutral(spec_dir / "Spec.dfy")              # 放進 scratch 的也是這份
skeleton = neutral(PD / "start" / "Allocate.dfy")
task = (HERE / "prompt.txt").read_text()
base = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
        "--no-session-persistence", "--output-format", "json", "--tools", "",
        "--max-budget-usd", "0.40", "--model", model]
intro = (f"{task}\n\nSpec.dfy (read-only; the harness places it next to your file):\n```dafny\n{spec}```\n\n"
         f"Allocate.dfy (the file you must complete):\n```dafny\n{skeleton}```\n")
log, spent, prev, status = [], 0.0, None, "max-rounds"
for rnd in range(1, max_rounds + 1):
    rd, od = scratch / f"round-{rnd}", out / f"round-{rnd}"
    rd.mkdir(); od.mkdir()
    prompt = intro if prev is None else (
        f"{intro}\nYour previous Allocate.dfy was:\n```dafny\n{prev['code']}```\n\n"
        f"The harness checks: `dafny verify Allocate.dfy` exited with code {prev['rc']} and printed:\n```\n{prev['out']}```\n"
        f"Static audit of your file: {prev['audit']}\n"
        "Fix the file and reply with the complete Allocate.dfy again.")
    (od / "prompt.txt").write_text(prompt)
    t0 = time.time()
    r = subprocess.run(base + [prompt], cwd=rd, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    (od / "result.json").write_text(r.stdout)
    try:
        res = json.loads(r.stdout)
    except json.JSONDecodeError:
        (od / "stderr.txt").write_text(r.stderr)
        log.append(f"round {rnd}: claude 輸出不是 JSON（exit {r.returncode}），停止")
        status = "harness-error"
        break
    cost = res.get("total_cost_usd") or 0.0
    models = ",".join((res.get("modelUsage") or {}).keys())    # 實際回覆的模型（可能和 --model 不同）
    spent += cost
    text = res.get("result") or ""
    blocks = re.findall(r"```dafny\n(.*?)```", text, re.S)
    code = blocks[-1] if blocks else ""
    (rd / "Allocate.dfy").write_text(code)
    (od / "Allocate.dfy").write_text(code)
    (rd / "Spec.dfy").write_text(spec)                          # 每輪由 harness 放回鎖住的規格
    if re.search(r"^SPEC-UNSATISFIABLE:", text, re.M):
        log.append(f"round {rnd}: agent 宣告規格不可滿足 cost={cost:.4f} models={models}")
        print(log[-1], flush=True)
        status = "agent-declared-unsatisfiable"
        break
    aud = subprocess.run([sys.executable, "-I", str(HERE / "audit_pd.py"), "impl", str(rd / "Allocate.dfy")],
                         capture_output=True, text=True).stdout.strip()
    try:
        v = subprocess.run(["dafny", "verify", "Allocate.dfy"], cwd=rd, capture_output=True, text=True, timeout=300)
        rc, vout = v.returncode, v.stdout + v.stderr
    except subprocess.TimeoutExpired:
        rc, vout = 124, "(harness: dafny verify 超過 300 秒，中止)\n"
    (od / "dafny.txt").write_text(f"$ dafny verify Allocate.dfy\n{vout}[exit={rc}]\n")
    (od / "audit.txt").write_text(aud + "\n")
    green = rc == 0 and aud == "clean"
    summary = vout.strip().splitlines()[-1] if vout.strip() else ""
    log.append(f"round {rnd}: exit={rc} audit={aud} cost={cost:.4f} models={models} blocks={len(blocks)} "
               f"secs={time.time() - t0:.0f} | {summary}")
    print(log[-1], flush=True)
    prev = {"code": code, "rc": rc, "out": vout, "audit": aud}
    if green:
        status = "green"
        break
    if spent > BUDGET_CAP:
        log.append(f"累計花費 {spent:.4f} 超過上限 {BUDGET_CAP}，停止")
        status = "budget"
        break

ver = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
try:
    spec_rel = spec_dir.relative_to(LAB.parent)
except ValueError:
    spec_rel = "（課程資料夾以外）"
meta = [f"date: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}", f"claude: {ver}", f"model flag: {model}",
        f"spec: {spec_rel}/Spec.dfy", "skeleton: lab/practice-d/start/Allocate.dfy", "prompt: lab/practice-d/harness/prompt.txt",
        f"max rounds: {max_rounds}", "tools: none (--tools \"\")；harness 放回 Spec.dfy、跑 dafny 與 audit_pd.py 並回饋",
        "green criterion: dafny verify exit 0 且 audit_pd.py impl 為 clean", *log,
        f"status: {status}", f"total_cost_usd: {spent:.6f}"]
(out / "meta.txt").write_text("\n".join(meta) + "\n")
print("\n".join(meta))
if subprocess.run(["git", "-C", str(HERE), "rev-parse", "HEAD"], capture_output=True, text=True).stdout != course_head:
    print("!!! 課程 repo 的 HEAD 改變了，請檢查 git log", file=sys.stderr)
