#!/usr/bin/env python3
"""分享前掃描（Ch 24）：要分享出去的檔案裡有沒有個資或真實名字。

  uv run python scripts/preshare_scan.py artifacts/prototype/index.html artifacts/prototype/fixtures.json

- 規則層：沿用 scripts/deid.py 的 RULES（email、身分證／居留證、員工編號、手機、市話）。
- 名冊層：data/feedback/private/roster.csv 的每個名字（回饋裡出現過的人名、公司、地址）。
  名冊本身在 private/，只在本機讀，不會被分享。
- 原型提示：檢查有沒有「原型」標示、有沒有外部網址。
找到任何規則命中或名冊命中就 exit 1。圖片（PNG）掃不到，截圖要人看。
"""
from __future__ import annotations

import csv
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
import deid  # noqa: E402


def main() -> int:
    files = [pathlib.Path(a) for a in sys.argv[1:]]
    if not files:
        print(__doc__)
        return 2
    roster = list(csv.DictReader((LAB / "data/feedback/private/roster.csv").open(encoding="utf-8")))
    bad = 0
    for f in files:
        text = (LAB / f).read_text(encoding="utf-8")
        rule_hits = [(kind, m.group(0)) for kind, _, rx in deid.RULES for m in rx.finditer(text)]
        name_hits = sorted({r["name"] for r in roster if r["name"] and r["name"] in text})
        has_label = "原型" in text
        urls = re.findall(r"https?://[^\s\"'<>]+", text)
        print(f"{f}: 規則命中 {len(rule_hits)}、名冊命中 {len(name_hits)}、"
              f"標明原型 {'是' if has_label else '否'}、外部網址 {len(urls)}")
        for kind, hit in rule_hits:
            print(f"  規則 {kind}: {hit}")
        for n in name_hits:
            print(f"  名冊: {n}")
        bad += bool(rule_hits or name_hits or not has_label)
    print("結果：", "有要處理的項目" if bad else "沒有命中")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
