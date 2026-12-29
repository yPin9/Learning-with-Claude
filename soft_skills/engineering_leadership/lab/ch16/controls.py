"""流程對策檢查器：uv run python ch16/controls.py 表.csv

一條對策要改到流程本身：有固定動作、有人負責、留下紀錄、由另一個人抽查、看到什麼數字就停。
"""
import csv
import re
import sys
from pathlib import Path

COLS = ["關卡", "動作", "負責人", "留下的紀錄", "抽查的人", "多久看一次", "看到什麼就停"]
SOFT = ("提醒", "宣導", "注意", "提高意識", "保持客觀", "教育訓練", "上課", "避免偏見")
GROUP = ("大家", "全體", "各主管", "所有主管", "團隊", "委員會")


def check(table):
    """回傳問題清單；空清單代表格式過關，不代表對策有效。"""
    bad = []
    if not table:
        return ["一條對策都沒有"]
    for i, r in enumerate(table, 1):
        tag = f"第 {i} 條（{r.get('關卡') or '沒寫關卡'}）"
        blank = [c for c in COLS if not (r.get(c) or "").strip()]
        if blank:
            bad.append(f"{tag}：沒有填 {'、'.join(blank)}")
            continue
        if any(w in r["動作"] for w in SOFT):
            bad.append(f"{tag}：動作是「{r['動作']}」，靠的是當下記得，流程沒有變")
        for c in ("負責人", "抽查的人"):
            if any(w in r[c] for w in GROUP) or re.search("[、和與]", r[c]):
                bad.append(f"{tag}：{c}要是一個人，現在是「{r[c]}」")
        if r["負責人"] == r["抽查的人"]:
            bad.append(f"{tag}：自己抽查自己")
        if not re.search(r"\d|[一二兩三四五六七八九十]", r["看到什麼就停"]):
            bad.append(f"{tag}：停下來的條件沒有數量，到時候會變成看心情")
    return bad


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("用法：controls.py 表.csv")
    with open(sys.argv[1], encoding="utf-8", newline="") as f:
        t = list(csv.DictReader(f))
    bad = check(t)
    print(f"{Path(sys.argv[1]).name}：{len(t)} 條，" + (f"{len(bad)} 個問題" if bad else "通過"))
    for b in bad:
        print("  -", b)
    sys.exit(bool(bad))
