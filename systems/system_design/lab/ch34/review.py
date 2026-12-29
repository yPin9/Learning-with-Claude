"""自動檢查和提問清單，各看到什麼。marks.csv 是本課作者的判斷，而且是知道結局之後標的。"""
import csv
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

sys.path.insert(0, ".")
from ch34.doc_lint import check
from sdlab import costs
from sdlab.stats import table


def read(name):
    with open(f"ch34/{name}", encoding="utf-8", newline="") as f: return list(csv.DictReader(f))


Q = {r["id"]: r for r in read("questions.csv")}
HIT = defaultdict(dict)
for r in read("marks.csv"): HIT[r["sd"]][r["question"]] = r["answer"]
OLD = sorted(Path("ch34/old").glob("*.md"))
SIX = ["-".join(p.name.split("-")[:2]) for p in OLD]; REST = sorted(set(HIT) - set(SIX))


def covers(qs, issues): return sum(bool(set(qs) & set(HIT[i])) for i in issues)


def shortest(issues):
    """能抓到全部 issues 的最短清單，每一種組合都列出來。"""
    for k in range(1, len(Q) + 1):
        found = [c for c in combinations(Q, k) if covers(c, issues) == len(issues)]
        if found: return found


def main():
    assert len(Q) == 20 and all(q in Q for m in HIT.values() for q in m) and len(HIT) == 14 and SIX, "資料對不上"
    print(f"[六份舊決定，改寫成設計文件] 檢查器 vs 提問"); rows = []
    for p, sd in zip(OLD, SIX):
        first = min(HIT[sd], key=int); rows.append((sd, "；".join(check(p).bad[:1]) or "通過", f"第 {first} 題", HIT[sd][first]))
    table(rows, ["後來的問題", "檢查器說", "哪一題會問到", "照實回答會說出"])
    lists = shortest(SIX); k = len(lists[0]); n = sorted(covers(c, REST) for c in lists)
    print(f"[把清單縮短] 抓得到這六個的最短清單是 {k} 題，有 {len(lists)} 種選法")
    print(f"  拿去問沒看過的另外 {len(REST)} 個設計問題：抓到 {n[0]}～{n[-1]} 個；完整 20 題抓到 {covers(Q, REST)} 個")
    tickets = defaultdict(int)
    for r in costs.read("incidents.csv"): tickets[r["design_issue"]] += int(r["tickets"])
    by = sorted(((sum(tickets[i] for i in HIT if q in HIT[i]), len([i for i in HIT if q in HIT[i]]), q) for q in Q), reverse=True)
    print("[只問一題的話] 照 2026 年客服單排，前五名"); total = sum(tickets.values())
    table([(f"第 {q} 題", Q[q]["question"], n, f"{t / total:.0%}") for t, n, q in by[:5]], ["", "問題", "碰到幾個設計問題", "占客服單"], right=(2, 3))


if __name__ == "__main__": main()
