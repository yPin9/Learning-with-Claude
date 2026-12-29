"""去年 12 件事故按設計問題合計：客服單、金額，以及一次評審的成本。金額只算客服單，漏掉的寫在教材裡。"""
import sys
from collections import defaultdict

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

WRITE, PEOPLE, HOURS = 2.0, 6, 1.5      # 作者多寫 2 人日；6 個人各花 1.5 小時（讀 30 分、談 60 分）。都是假設
REVIEW = (WRITE + PEOPLE * HOURS / 8) * case.PERSON_DAY


def by_issue():
    out = defaultdict(list)
    for r in costs.read("incidents.csv"): out[r["design_issue"]].append(r)
    return out


def main():
    G = by_issue(); T = {k: sum(int(r["tickets"]) for r in v) for k, v in G.items()}; total = sum(T.values())
    print(f"[一次評審] {WRITE:.0f} 人日撰寫＋{PEOPLE} 人 × {HOURS} 小時 ＝ NT${REVIEW:,.0f}，約等於 {REVIEW / case.TICKET_COST:.0f} 張客服單")
    print(f"[2026 年事故，按設計問題] 共 {total:,} 張客服單")
    rows = [(k, len(G[k]), sum(int(r["minutes"]) for r in G[k]), f"{n:,}", f"{n * case.TICKET_COST:,}", f"{n / total:.0%}", "是" if n * case.TICKET_COST > REVIEW else "否")
            for k, n in sorted(T.items(), key=lambda x: -x[1])]
    table(rows, ["設計問題", "事故", "分鐘", "客服單", "NT$", "占比", "比一次評審貴"], right=(1, 2, 3, 4, 5))
    top = max(costs.read("incidents.csv"), key=lambda r: int(r["tickets"])); rest = total - int(top["tickets"])
    print(f"拿掉 {top['id']} 一件，總數剩 {rest:,} 張，{top['design_issue']} 占 {(T[top['design_issue']] - int(top['tickets'])) / rest:.0%}")


if __name__ == "__main__": main()
