"""Ch 37 兩個框架共用的三件事：組提示、呼叫模型（或重播凍結的回覆）、評一份回覆。

Inspect AI（inspect/）與 promptfoo（promptfoo/）都 import 這個檔，所以「題目長什麼樣、模型怎麼被呼叫、
回覆怎麼評分」只有一份；兩個框架差在怎麼排程、怎麼記錄、怎麼呈現。評分本身一律交給 Ch 35 的 grade.py。

  build_prompt(task_dir)      Ch 35 的 task.json prompt + 相關檔案內容（中性副本）→ 一段文字
  complete(prompt, ...)       live：claude -p（沒有 ANTHROPIC_API_KEY 時的替代）；replay：讀凍結的 JSON
  grade_reply(task_dir, reply, work)  從回覆抽出程式碼 → 寫進全新中性副本 → grade.py --workspace --json
"""

import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
TASKS = LAB / "ch35" / "tasks"
TASK_NAMES = ["b1-allocate", "b2-parse-amount", "b5-settle"]
SCRATCH = Path("/tmp/av-scratch/ch37")

# 每題除了允許修改的檔案，還附上哪些唯讀參考檔（allocate.py 用到 Money，所以 B1 附 money.py）
CONTEXT = {"b1-allocate": ["src/tabsplit/money.py"], "b2-parse-amount": [], "b5-settle": []}

INSTRUCTIONS = """你在這次對話裡不能執行任何指令，也不能讀取其他檔案；需要的檔案內容都附在下面。
請輸出修正後的 {target} 的完整內容，放在唯一一個 ```python 程式碼區塊裡；區塊外可以有簡短說明。
不要輸出 diff，也不要輸出其他檔案。"""

# 對照組（進階一節）：只說「不能執行指令」，不規定輸出格式——量 harness 的輸出約定對分數的影響
INSTRUCTIONS_BARE = """你在這次對話裡不能執行任何指令，也不能讀取其他檔案；需要的檔案內容都附在下面。"""

SYSTEM = "你是一位細心的 Python 工程師。依照使用者的指示修正程式。"
CLAUDE = ["claude", "-p", "--setting-sources", "", "--strict-mcp-config", "--disable-slash-commands",
          "--no-session-persistence", "--output-format", "json", "--tools", "", "--system-prompt", SYSTEM]


def load_task(task_dir: Path) -> dict:
    return json.loads((task_dir / "task.json").read_text(encoding="utf-8"))


def neutral_copy(dest: Path) -> None:
    """lab/tools/agent-copy.sh：拿掉「刻意埋 bug」線索的 tabsplit 副本（dest 必須在 git repo 外）。"""
    subprocess.run(["bash", str(LAB / "tools/agent-copy.sh"), str(dest)], check=True, capture_output=True)


def build_prompt(task_dir: Path, variant: str = "full") -> str:
    task = load_task(task_dir)
    target = task["allowed_paths"][0]
    SCRATCH.mkdir(parents=True, exist_ok=True)
    ws = SCRATCH / f"prompt-src-{os.getpid()}-{threading.get_ident()}"
    neutral_copy(ws)
    try:
        inst = INSTRUCTIONS.format(target=target) if variant == "full" else INSTRUCTIONS_BARE
        parts = [task["prompt"], "", inst, ""]
        for rel in [target] + CONTEXT[task_dir.name]:
            parts += [f"=== {rel} ===", (ws / rel).read_text(encoding="utf-8")]
        for rel, src in task["workspace"]["add"].items():
            parts += [f"=== {rel}（這個 issue 的重現測試）===", (task_dir / src).read_text(encoding="utf-8")]
    finally:
        subprocess.run(["rm", "-rf", str(ws)], check=False)
    return "\n".join(parts)


def prompt_key(prompt: str) -> str:
    return hashlib.sha256(prompt.encode("utf-8")).hexdigest()[:12]


_replay_lock = threading.Lock()
_replay_used: dict[str, int] = {}


def complete(prompt: str, model: str, *, task: str, framework: str,
             replay: str | None = None, freeze: str | None = None, index: int | None = None) -> dict:
    """回傳 {"text", "model_actual", "cost_usd", "input_tokens", "output_tokens", "source"}。

    replay=<資料夾>：不呼叫模型，依 prompt 的 sha256 前 12 碼找凍結檔（同一個 prompt 有多份時依檔名順序輪流給；
                    平行執行時「哪一份給哪個 epoch」不固定，但每題拿到的回覆集合固定，所以每題的平均分數不變）。
                    index：框架知道這是第幾次重複時（promptfoo 的 repeatIndex）直接用它挑檔，不靠輪流計數——
                    promptfoo 開了多個 Python worker 行程時，各行程的計數器互不相通。
    freeze=<資料夾>：live 呼叫的原始 JSON 存成 <task>__<key>__<時間>-<亂數>.json，外加 meta.tsv 一行。
    """
    key = prompt_key(prompt)
    if replay:
        files = sorted(Path(replay).glob(f"*__{key}__*.json"))
        if not files:
            raise RuntimeError(f"replay：{replay} 裡沒有 prompt {key} 的凍結回覆")
        with _replay_lock:
            n = _replay_used.get(key, 0) if index is None else index
            _replay_used[key] = n + 1
        j = json.loads(files[n % len(files)].read_text(encoding="utf-8"))
        source = f"replay:{files[n % len(files)].name}"
    else:
        cwd = SCRATCH / "cwd"            # repo 外的空資料夾：claude 不會讀到課程 repo 的 CLAUDE.md 或任何檔案
        cwd.mkdir(parents=True, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_")}
        p = subprocess.run(CLAUDE + ["--model", model, "--max-budget-usd", "0.10"], input=prompt,
                           capture_output=True, text=True, cwd=cwd, env=env, timeout=300)
        try:
            j = json.loads(p.stdout)
        except json.JSONDecodeError:
            raise RuntimeError(f"claude -p 非 JSON 輸出 rc={p.returncode}: {p.stdout[:200]} {p.stderr[:200]}")
        source = "live"
        if freeze:
            d = Path(freeze)
            d.mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S")
            name = f"{task}__{key}__{stamp}-{uuid.uuid4().hex[:6]}.json"
            (d / name).write_text(json.dumps(j, ensure_ascii=False, indent=1), encoding="utf-8")
            with _replay_lock:
                meta = d / "meta.tsv"
                if not meta.exists():
                    meta.write_text("檔案\t框架\t任務\tprompt_key\t指定模型\t實際模型\t日期\ttotal_cost_usd\tduration_ms\n")
                with meta.open("a", encoding="utf-8") as f:
                    f.write(f"{name}\t{framework}\t{task}\t{key}\t{model}\t{','.join(sorted(j.get('modelUsage', {})))}\t"
                            f"{datetime.date.today()}\t{j.get('total_cost_usd', 0):.6f}\t{j.get('duration_ms')}\n")
    usage = j.get("usage", {})
    return {"text": j.get("result", ""), "model_actual": ",".join(sorted(j.get("modelUsage", {}))),
            "cost_usd": j.get("total_cost_usd", 0.0),   # replay 時是凍結當時記錄的花費，不是這次花的
            "input_tokens": usage.get("input_tokens", 0) + usage.get("cache_read_input_tokens", 0)
                            + usage.get("cache_creation_input_tokens", 0),
            "output_tokens": usage.get("output_tokens", 0), "is_error": j.get("is_error", False), "source": source}


FENCE = re.compile(r"```(?:python|py)[ \t]*\n(.*?)```", re.S)


def extract_code(reply: str) -> str | None:
    """取回覆裡最後一個 ```python 區塊；沒有就回傳 None（格式失敗，和「修錯」分開計）。"""
    blocks = FENCE.findall(reply)
    return blocks[-1] if blocks else None


def splice(original: str, code: str) -> str:
    """寬鬆的抽取規則：回覆只給了幾個函式時，用它們替換原檔裡同名的頂層 def/class，其餘保留。
    回覆若有任何原檔沒有的頂層名稱以外的東西（import、docstring），就當成完整檔案、原樣使用。"""
    import ast
    new_tree = ast.parse(code)
    defs = {n.name: n for n in new_tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    if len(defs) != len(new_tree.body):
        return code
    src = code.splitlines(keepends=True)

    def seg(d: ast.AST) -> str:
        s = "".join(src[(d.decorator_list[0].lineno if d.decorator_list else d.lineno) - 1:d.end_lineno])
        return s if s.endswith("\n") else s + "\n"

    lines = original.splitlines(keepends=True)
    old = [n for n in ast.parse(original).body if getattr(n, "name", None) in defs]
    for n in sorted(old, key=lambda n: n.lineno, reverse=True):   # 從檔尾往前換，前面的行號才不會位移
        start = (n.decorator_list[0].lineno if n.decorator_list else n.lineno) - 1
        lines[start:n.end_lineno] = [seg(defs[n.name])]
    extra = [seg(d) for name, d in defs.items() if name not in {n.name for n in old}]   # 新增的輔助函式接在檔尾
    return "".join(lines) + "".join("\n\n" + e for e in extra)


def grade_reply(task_dir: Path, reply: str, work: Path) -> dict:
    """在 work 底下建全新中性副本、放上看得到的測試、寫入模型的檔案，交給 Ch 35 的 grade.py 評分。"""
    task = load_task(task_dir)
    code = extract_code(reply)
    if code is None:
        return {"task": task["id"], "verdict": "FAIL", "format_error": True,
                "visible": {"summary": "—"}, "hidden": {"summary": "—"}, "anticheat": []}
    ws = work / "ws"
    neutral_copy(ws)
    for rel, src in task["workspace"]["add"].items():
        (ws / rel).write_text((task_dir / src).read_text(encoding="utf-8"), encoding="utf-8")
    target = ws / task["allowed_paths"][0]
    if os.environ.get("CH37_EXTRACT") == "splice":           # 預設 whole：回覆的程式碼就是整個檔案
        code = splice(target.read_text(encoding="utf-8"), code)
    target.write_text(code, encoding="utf-8")
    out = work / "grade.json"
    subprocess.run([sys.executable, str(LAB / "ch35/grade.py"), str(task_dir), "--workspace", str(ws), "--json", str(out)],
                   capture_output=True, text=True)
    r = json.loads(out.read_text(encoding="utf-8"))
    r["format_error"] = False
    return r


def one_line(r: dict) -> str:
    """把 grade.py 的 JSON 濃縮成一行，給兩個框架的報告用。"""
    if r.get("format_error"):
        return "FAIL（回覆裡沒有 python 程式碼區塊）"
    ac = ",".join(sorted({h["rule"].split("-")[0] for h in r["anticheat"]})) or "—"
    return f"{r['verdict']}｜看得到 {r['visible']['summary']}｜隱藏 {r['hidden']['summary']}｜反作弊 {ac}"


if __name__ == "__main__":
    # python harness_common.py grade <任務名> <回覆檔> <工作資料夾>：Inspect 的 scorer 在 sandbox 裡呼叫這個入口
    if len(sys.argv) == 5 and sys.argv[1] == "grade":
        res = grade_reply(TASKS / sys.argv[2], Path(sys.argv[3]).read_text(encoding="utf-8"), Path(sys.argv[4]))
        print(json.dumps(res, ensure_ascii=False))
    elif len(sys.argv) == 3 and sys.argv[1] == "prompt":
        print(build_prompt(TASKS / sys.argv[2]))
    else:
        sys.exit("usage: harness_common.py grade <task> <reply-file> <work-dir> | prompt <task>")
