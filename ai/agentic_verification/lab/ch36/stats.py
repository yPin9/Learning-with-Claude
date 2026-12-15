"""印出 SWE-bench Verified 500 題的欄位統計（HuggingFace datasets-server /statistics 的回傳）。

用法：python -I stats.py <statistics JSON>
"""

import json
import sys

d = json.load(open(sys.argv[1], encoding="utf-8"))
cols = {c["column_name"]: c["column_statistics"] for c in d["statistics"]}
print(f"題數 {d['num_examples']}（partial={d['partial']}）")
for name in ("FAIL_TO_PASS", "PASS_TO_PASS"):
    s = cols[name]
    print(f"{name:<13} 每題測試數：最少 {s['min']}、中位數 {s['median']}、平均 {s['mean']}、最多 {s['max']}")
    print(f"{'':<13} 直方圖 {s['histogram']['hist']}（區間起點 {s['histogram']['bin_edges'][:4]}...）")
repos = sorted(cols["repo"]["frequencies"].items(), key=lambda kv: -kv[1])
print("repo 分布：" + "、".join(f"{k} {v}" for k, v in repos[:4]) + f" …共 {len(repos)} 個 repo")
order = ["<15 min fix", "15 min - 1 hour", "1-4 hours", ">4 hours"]
diff = cols["difficulty"]["frequencies"]
print("difficulty：" + "、".join(f"{k} {diff[k]}" for k in order))
