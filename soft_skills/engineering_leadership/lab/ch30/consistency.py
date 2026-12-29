"""把同一份策略給五位主管，各自回答六個還沒發生的問題，看答案一不一樣。答案是虛構的。"""
import csv
from collections import Counter
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEADS = ["宗翰", "文傑", "詩涵", "家豪", "志偉"]


def load():
    with open(HERE / "answers.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or any(r[k] not in ("做", "不做", "等") for r in rows for k in LEADS):
        raise ValueError("沒有答案，或有人沒答")
    return rows


def pad(s, n):
    return s + " " * (n - sum(1 + (ord(c) > 0x2e80) for c in s))


def agree(r):
    """任選兩位主管，答案相同的比例。五個人一共十對。"""
    pairs = list(combinations([r[k] for k in LEADS], 2))
    return sum(a == b for a, b in pairs) / len(pairs)


if __name__ == "__main__":
    data = load()
    for v in ("v0", "第一版", "第二版"):
        rs = [r for r in data if r["version"] == v]
        print(f"[{v}] 任兩位主管答案相同 {sum(map(agree, rs)) / len(rs):.0%}；五位完全一致 {sum(agree(r) == 1 for r in rs)}/{len(rs)} 題")
        for r in rs:
            c = Counter(r[k] for k in LEADS)
            print("  " + pad(r["question"], 42) + "  ".join(f"{k} {c[k]}" for k in ("做", "等", "不做")))
    print(f"[什麼都不看、三個答案隨便選] 任兩位相同的期望值 {1 / 3:.0%}")
