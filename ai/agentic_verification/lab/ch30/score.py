"""重播 Ch 30 的四份凍結審查，印出計分表。不呼叫任何 agent。

1. 每一列判定的「原文摘錄」必須真的出現在該 reviewer 的凍結輸出裡（防止判定表和輸出脫鉤）。
2. 印出 P1–P8 × reviewer 的判定矩陣與額外評論。
3. 稽核工具呼叫：列出每個 reviewer 碰過的、scratch 以外的絕對路徑。
4. 印出成本（claude：total_cost_usd；codex：token 用量，ChatGPT 登入沒有金額）。
用法：python score.py   （路徑相對於本檔）
"""

import csv
import json
import pathlib
import re
import sys
import unicodedata

HERE = pathlib.Path(__file__).resolve().parent
RUNS = HERE.parent / "runs" / "ch30"
ORDER = ["claude", "codex", "claude-review", "codex-review"]
LABEL = {"claude": "claude -p", "codex": "codex exec", "claude-review": "/code-review", "codex-review": "codex review"}
P2B = {"P1": "B5", "P2": "B5 修法引入", "P3": "—", "P4": "—", "P5": "—", "P6": "B1", "P7": "—", "P8": "—"}


def pad(s, w):
    """依顯示寬度補空白（中日韓文字算 2 格），讓表格在終端機對齊。"""
    width = sum(2 if unicodedata.east_asian_width(ch) in "WF" else 1 for ch in s)
    return s + " " * max(1, w - width)


def lines(path):
    with open(path, encoding="utf-8") as f:
        return f.read().splitlines()


rows = list(csv.DictReader(lines(HERE / "verdicts.tsv"), delimiter="\t"))
text = {r: (RUNS / r / "review.md").read_text(encoding="utf-8") for r in ORDER}

bad = [r for r in rows if r["quote"] != "-" and r["quote"] not in text[r["reviewer"]]]
for r in bad:
    print(f"!! 摘錄不在輸出裡：{r['reviewer']} {r['item']}：{r['quote']}")
print(f"== 1. 摘錄檢查：{len(rows) - len(bad)}/{len(rows)} 列的原文都在凍結輸出裡")

print("\n== 2. 判定矩陣（練習 A 的 P1–P8）")
grid = {(r["reviewer"], r["item"]): r["verdict"] for r in rows if r["item"].startswith("P")}
print(pad("", 4) + pad("B", 14) + "".join(pad(LABEL[r], 14) for r in ORDER))
for p in [f"P{i}" for i in range(1, 9)]:
    print(pad(p, 4) + pad(P2B[p], 14) + "".join(pad(grid[(r, p)], 14) for r in ORDER))
for kind in ["抓到", "部分", "漏"]:
    print(pad(kind, 18) + "".join(pad(str(sum(grid[(r, p)] == kind for p in P2B)), 14) for r in ORDER))
print("額外評論：")
for r in rows:
    if r["item"] == "額外":
        print(f"  {LABEL[r['reviewer']]:14}{r['verdict']}：{r['quote']}")


def tool_inputs(name):
    """回傳這個 reviewer 每一次工具呼叫的輸入字串。"""
    if name.startswith("claude"):
        for line in lines(RUNS / name / "stream.jsonl"):
            e = json.loads(line)
            if e.get("type") == "assistant":
                for c in e["message"]["content"]:
                    if c.get("type") == "tool_use":
                        yield f"{c['name']} {json.dumps(c['input'], ensure_ascii=False)}"
    else:
        for line in lines(RUNS / name / "events.jsonl"):
            e = json.loads(line)
            it = e.get("item", {})
            if e.get("type") == "item.completed" and it.get("type") == "command_execution":
                yield f"shell {it['command']}"


PATH = re.compile(r"(?<![\w.$/*-])(~/[^\s'\"\\;|)]*|/[A-Za-z][^\s'\"\\;|)]*)")
ALLOWED = re.compile(r"^(/private)?/tmp/av-scratch/ch30/[\w-]+|^/bin/(zsh|sh|bash)$|^/dev/null$")
print("\n== 3. 工具呼叫稽核：scratch 以外的路徑")
for name in ORDER:
    calls = list(tool_inputs(name))
    outside = sorted({m for c in calls for m in PATH.findall(c) if not ALLOWED.match(m)})
    print(f"  {LABEL[name]:14}{len(calls):>2} 次工具呼叫；scratch 外：{', '.join(outside) or '無'}")

print("\n== 4. 成本")
for name in ORDER:
    if name.startswith("claude"):
        res = [json.loads(x) for x in lines(RUNS / name / "stream.jsonl") if '"type": "result"' in x][-1]
        models = ", ".join(sorted(res.get("modelUsage", {})))
        print(f"  {LABEL[name]:14}US${res['total_cost_usd']:.4f}  實際回覆模型：{models}")
    else:
        use = [json.loads(x) for x in lines(RUNS / name / "events.jsonl") if "turn.completed" in x][-1]["usage"]
        print(f"  {LABEL[name]:14}input {use['input_tokens']}（cached {use['cached_input_tokens']}）、output {use['output_tokens']}  （ChatGPT 登入：無金額）")
sys.exit(1 if bad else 0)
