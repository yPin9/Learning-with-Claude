"""回饋句子的字面分類器：具體、空泛、人格。用法：classify.py [檔案.csv ...]；不給就用 data/feedback.csv、unseen.csv（逐字稿裡的句子）與 tricky.csv（故意刁難）。"""
import csv
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINDS = ["具體", "空泛", "人格"]
WHEN = r"昨天|今天|上週|這週|週[一二三四五六日]|[一二三四五六七八九十\d]+月|第[一二三四]季"
COUNT = r"[一二兩三四五六七八九十\d]+\s?(個|次|件|則|週|天|分鐘|倍|小時|成)"
ACT = r"說|寫|問|找|改|做完|提出|送出|縮到|通知|遲到|對一次"
TRAIT = r"你(太|很|真|是不是)|就是"


def classify(s):
    facts = bool(re.search(WHEN, s)) + bool(re.search(COUNT, s))
    if facts and re.search(ACT, s):
        return "具體"
    return "人格" if re.search(TRAIT, s) else "空泛"


def report(path):
    items = list(csv.DictReader(open(path, encoding="utf-8")))
    if not items:
        raise SystemExit(f"{path} 沒有任何一句")
    if bad := {r["label"] for r in items} - set(KINDS):
        raise SystemExit(f"{path} 有不認識的標記：{bad}")
    m = Counter((r["label"], classify(r["text"])) for r in items)
    right = sum(m[k, k] for k in KINDS)
    print(f"[{Path(path).name}] {len(items)} 句，規則和人工一致 {right} 句")
    print("  人工＼規則" + "".join(f"{k:>5}" for k in KINDS))
    for a in KINDS:
        print(f"  {a:<8}" + "".join(f"{m[a, b]:>7}" for b in KINDS))
    for r in items:
        if classify(r["text"]) != r["label"]:
            print(f"  ✗ {r['id']} 人工「{r['label']}」規則「{classify(r['text'])}」：{r['text'][:30]}{'…' if len(r['text']) > 30 else ''}")
    return items


if __name__ == "__main__":
    for f in sys.argv[1:] or [HERE.parent / "data/feedback.csv", HERE / "unseen.csv", HERE / "tricky.csv"]:
        report(f)
