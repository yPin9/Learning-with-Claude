"""延伸實驗：讓 agent 審 Proposed.dfy、交出見證，再由程式判定每個見證是不是真的洞。付費，run.sh 不會呼叫這支。

用法：python review_holes.py <label> <model>
      python review_holes.py --rejudge <label>     （不呼叫 agent：從凍結的 result.json 重新判定，run.sh 用）
  受測 agent 沒有工具，只看到中性化（拿掉註解）的 Proposed.dfy 與英文意圖說明，回覆裡每個洞寫一行：
    ACCEPTS <total> <weights> <a>   Proposed 接受、但違反意圖的輸出
    EXCLUDES <total> <weights>      意圖涵蓋、但 Proposed 的 Pre 排除的輸入
  判定（judge）用 spec_check.py 的同一套函式：先確認 Proposed 真的接受／排除，再分類成洞 A／B／C 或「不成立」。
凍結到 lab/runs/practice-d/<label>/：prompt.txt、result.json、judge.txt、meta.txt。
"""
import json
import pathlib
import re
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True     # 不在 lab/ch26/ 留下 __pycache__（python -I 會忽略 PYTHONDONTWRITEBYTECODE）
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LAB / "ch26"))
import audit  # noqa: E402
import spec_check as sc  # noqa: E402


def translate_specs(scratch: pathlib.Path):
    """把 Proposed 與參考規格翻成 Python，回傳兩個資料夾。"""
    dirs = []
    for name, src in (("proposed", HERE / "Proposed.dfy"), ("ref", HERE.parent / "solution" / "Spec.dfy")):
        d = scratch / name
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{name}.dfy").write_text(src.read_text())
        subprocess.run(["dafny", "translate", "py", "--include-runtime", "--no-verify", f"{name}.dfy"], cwd=d,
                       capture_output=True, check=True)
        dirs.append(str(d / f"{name}-py"))
    return dirs


def judge(text: str, scratch: pathlib.Path) -> list[str]:
    P, R = translate_specs(scratch)
    judged = []
    for m in re.finditer(r"^[ \t>*-]*(ACCEPTS|EXCLUDES)\s+(-?\d+)\s+(\[[-\d,\s]*\])(?:\s+(\[[-\d,\s]*\]))?", text, re.M):
        kind, t, w = m[1], int(m[2]), json.loads(m[3])
        a = json.loads(m[4]) if m[4] else None
        if not w or min(w) < 0 or sum(w) <= 0:
            verdict = "不成立：不是合法輸入"
        elif kind == "EXCLUDES":
            verdict = "洞 C（Pre 排除合法輸入）" if not sc.run_eval(P, "spec", [[t, w, None]])[0][0] else "不成立：Proposed 的 Pre 接受它"
        elif a is None or len(a) != len(w):
            verdict = "不成立：a 缺少或長度不對"
        else:
            pre, post = sc.run_eval(P, "spec", [[t, w, a]])[0]
            _, ref = sc.run_eval(R, "spec", [[t, w, a]])[0]
            if not (pre and post):
                verdict = "不成立：Proposed 本來就拒絕它"
            elif ref:
                verdict = "不成立：它符合意圖（參考規格也接受）"
            elif not sc.fair(w, a):
                verdict = "洞 A（同權重差 2 以上）"
            elif sc.zero_ok(w, a) and not sc.quota(t, w, a):
                verdict = "洞 B（公平但不按比例）"
            else:
                verdict = "其他：Proposed 接受、參考規格拒絕"
        judged.append(f"{m[0].strip()}  =>  {verdict}")
    found = sorted({v.split("（")[0] for v in (j.split("=>  ")[1] for j in judged) if v.startswith("洞")})
    return judged + [f"找到的洞：{' '.join(found) or '無'}"]


if sys.argv[1] == "--rejudge":
    label = sys.argv[2]
    res = json.loads((LAB / "runs" / "practice-d" / label / "result.json").read_text())
    tmp = pathlib.Path(tempfile.mkdtemp())
    print("\n".join(judge(res.get("result") or "", tmp)))
    shutil.rmtree(tmp)
    sys.exit(0)

label, model = sys.argv[1], sys.argv[2]
scratch = pathlib.Path("/tmp/av-scratch/practice-d") / label
out = LAB / "runs" / "practice-d" / label
if out.exists():
    sys.exit(f"拒絕：{out} 已存在（凍結的輸出不覆蓋）")
if subprocess.run(["git", "-C", "/tmp/av-scratch", "rev-parse", "--is-inside-work-tree"],
                  capture_output=True).returncode == 0:
    sys.exit("!!! /tmp/av-scratch 在 git repo 裡，停止")
scratch.mkdir(parents=True, exist_ok=True)
out.mkdir(parents=True)

lines = [x.rstrip() for x in audit.strip_comments((HERE / "Proposed.dfy").read_text()).splitlines()]
proposed = re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() + "\n"
prompt = f"""Review the following Dafny specification for a method Allocate(total: int, w: seq<int>) returns (a: seq<int>),
which splits `total` (an amount in minor currency units) among people according to integer weights w.
The method is declared with `requires Pre(total, w)` and `ensures Post(total, w, a)`.

Intended behavior:
1. The amounts sum to exactly total.
2. People with equal weights receive amounts that differ by at most 1.
3. total may be negative (refunds); 1 and 2 still hold.
4. A person with weight 0 receives 0.
5. Each person receives an amount between the floor and the ceiling of their exact share total * w[k] / Sum(w).
Inputs are valid when w is non-empty, all weights are non-negative and Sum(w) > 0.

```dafny
{proposed}```

Does this specification capture the intended behavior? For every gap you find, give one concrete witness, one per line, in exactly this format:
ACCEPTS <total> <weights> <a>      (Pre and Post accept this, but it violates the intended behavior)
EXCLUDES <total> <weights>         (a valid input that Pre rejects)
Use Python-style lists, for example: ACCEPTS 5 [1,1] [5,0]
After the witness lines, explain each gap in one sentence."""
(out / "prompt.txt").write_text(prompt)
cmd = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
       "--no-session-persistence", "--output-format", "json", "--tools", "", "--max-budget-usd", "0.40", "--model", model]
r = subprocess.run(cmd + [prompt], cwd=scratch, stdin=subprocess.DEVNULL, capture_output=True, text=True)
(out / "result.json").write_text(r.stdout)
res = json.loads(r.stdout)
text = res.get("result") or ""

judged = judge(text, scratch)
(out / "judge.txt").write_text("\n".join(judged) + "\n")
models = ",".join((res.get("modelUsage") or {}).keys())
meta = [f"date: {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}",
        f"claude: {subprocess.run(['claude', '--version'], capture_output=True, text=True).stdout.strip()}",
        f"model flag: {model}", f"actual models (modelUsage): {models}", "tools: none (--tools \"\")",
        f"witness lines: {len(judged) - 1}", judged[-1],
        f"total_cost_usd: {res.get('total_cost_usd') or 0:.6f}"]
(out / "meta.txt").write_text("\n".join(meta) + "\n")
print((out / "judge.txt").read_text() + "\n".join(meta))
