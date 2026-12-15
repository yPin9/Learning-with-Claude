"""Ch 46：把全課凍結的 claude 呼叫花費加總（lab/runs/ 底下每個 result 事件的 total_cost_usd）。

用法：python costs.py <lab/runs 目錄>
範圍與限制（章節引用時要一起說）：
  - 只算凍結在 lab/runs/ 的 Claude Code 呼叫；codex exec 不回報金額，沒有算進來。
  - 各章試跑、沒有凍結的呼叫不在這裡；某些章節正文引用的是其中一個子集，數字可能比這裡小。
  - 同一份 JSON 被存成兩個檔案時會重複計算；以 (花費, 毫秒, 輪數) 三元組在同一章內去重。
"""

import collections
import json
import pathlib
import statistics
import sys


def results(path: pathlib.Path):
    text = path.read_text(errors="replace")
    try:
        obj = json.loads(text)
        objs = obj if isinstance(obj, list) else [obj]
    except json.JSONDecodeError:                  # stream-json：一行一個事件
        objs = []
        for line in text.splitlines():
            if line.startswith("{"):
                try:
                    objs.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return [o for o in objs if isinstance(o, dict) and o.get("type") == "result" and "total_cost_usd" in o]


def main(root: pathlib.Path) -> None:
    seen = collections.defaultdict(set)
    for p in sorted(root.rglob("*")):
        if p.is_file() and p.suffix in (".json", ".jsonl", ".txt", ".log"):
            for o in results(p):
                key = (round(o["total_cost_usd"], 6), o.get("duration_ms"), o.get("num_turns"))
                seen[p.relative_to(root).parts[0]].add(key)
    print(f"{'章節':<12}{'呼叫':>6}{'US$':>9}{'牆鐘分鐘':>10}")
    tot_n = tot_c = tot_ms = 0
    for ch, keys in sorted(seen.items()):
        n, c, ms = len(keys), sum(k[0] for k in keys), sum(k[1] or 0 for k in keys)
        tot_n, tot_c, tot_ms = tot_n + n, tot_c + c, tot_ms + ms
        print(f"{ch:<12}{n:>6}{c:>9.4f}{ms / 60000:>10.1f}")
    print(f"{'合計':<12}{tot_n:>6}{tot_c:>9.4f}{tot_ms / 60000:>10.1f}")
    each = sorted(k[0] for keys in seen.values() for k in keys)
    print(f"每次呼叫：平均 US${tot_c / tot_n:.4f}，中位數 US${statistics.median(each):.4f}，最貴 US${each[-1]:.4f}")


if __name__ == "__main__":
    main(pathlib.Path(sys.argv[1]))
