#!/usr/bin/env python3
"""冷讀兩輪的計數（Ch 20）：不呼叫模型，只數凍結的冷讀輸出與 PM 的分桶表。

用法（在 lab/ 底下）：
  uv run python scripts/coldread_count.py
  uv run python scripts/coldread_count.py --log artifacts/cold-read-log.md --rounds runs/ch20_coldread/round1 runs/ch20_coldread/round2

數什麼：
  1. 每一輪凍結輸出（<run>/result.md）「必須用猜的地方」表格的列數。
  2. cold-read-log.md 裡第一欄是 1-nn 的列（第一輪的分桶表）：各桶幾處（欄名含「桶」）。
     第一欄是 2-nn 的列（第二輪的對照表）：各狀態幾處（欄名含「狀態」）、各桶幾處（欄名含「桶」）。
  3. 第一輪在「改 PRD」桶的，第二輪還在不在：分桶表欄名含「第二輪」的那一欄寫「消失」或「仍在」。
  4. 核對：分桶表的列數要等於第一輪輸出的列數，對照表的列數要等於第二輪輸出的列數；不相等 exit 1。
"""
import argparse
import collections
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent


def split_row(line: str) -> list:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def tables(md: str):
    lines = md.splitlines()
    i = 0
    while i < len(lines) - 1:
        if lines[i].lstrip().startswith("|") and re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", lines[i + 1]) and "-" in lines[i + 1]:
            header = split_row(lines[i])
            rows, j = [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append(split_row(lines[j]))
                j += 1
            yield header, rows
            i = j
        else:
            i += 1


def guess_rows(result_md: pathlib.Path) -> int:
    """冷讀輸出裡表頭有「必須猜什麼」的表格列數。"""
    n = 0
    for header, rows in tables(result_md.read_text(encoding="utf-8")):
        if any("必須猜" in h for h in header):
            n += len(rows)
    return n


def log_rows(md: str, prefix: str):
    for header, rows in tables(md):
        for r in rows:
            if re.fullmatch(rf"{prefix}-\d{{2}}", r[0].strip("* ")):
                yield header, r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default="artifacts/cold-read-log.md")
    ap.add_argument("--rounds", nargs=2, default=["runs/ch20_coldread/round1", "runs/ch20_coldread/round2"])
    a = ap.parse_args()
    md = (LAB / a.log).read_text(encoding="utf-8")
    n1, n2 = (guess_rows(LAB / r / "result.md") for r in a.rounds)
    problems = []

    r1 = list(log_rows(md, "1"))
    buckets, gone = collections.Counter(), collections.Counter()
    for header, r in r1:
        cols = {h: i for i, h in enumerate(header)}
        b = next((r[i] for h, i in cols.items() if "桶" in h), "")
        buckets[b] += 1
        g = next((r[i] for h, i in cols.items() if "第二輪" in h), "")
        if b == "改 PRD":
            gone[g] += 1
    r2 = list(log_rows(md, "2"))
    status, buckets2 = collections.Counter(), collections.Counter()
    for header, r in r2:
        cols = {h: i for i, h in enumerate(header)}
        status[next((r[i] for h, i in cols.items() if "狀態" in h), "")] += 1
        buckets2[next((r[i] for h, i in cols.items() if "桶" in h), "")] += 1

    print(f"第一輪輸出：必須用猜的地方 {n1} 處（{a.rounds[0]}/result.md）")
    print(f"第二輪輸出：必須用猜的地方 {n2} 處（{a.rounds[1]}/result.md）")
    print(f"第一輪分桶（{a.log}，{len(r1)} 列）：" + "、".join(f"{k} {v}" for k, v in buckets.most_common()))
    print("  其中「改 PRD」在第二輪：" + "、".join(f"{k} {v}" for k, v in gone.most_common()))
    print(f"第二輪對照（{len(r2)} 列）：" + "、".join(f"{k} {v}" for k, v in status.most_common()))
    print("  第二輪分桶：" + "、".join(f"{k} {v}" for k, v in buckets2.most_common()))
    if len(r1) != n1:
        problems.append(f"分桶表 {len(r1)} 列，第一輪輸出 {n1} 處")
    if len(r2) != n2:
        problems.append(f"對照表 {len(r2)} 列，第二輪輸出 {n2} 處")
    for p in problems:
        print("FAIL " + p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
