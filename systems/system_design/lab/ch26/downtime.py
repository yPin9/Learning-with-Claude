"""停機搬還是不停機搬：把停機換成客服單，和多花的人日比。單價在 case.py；分鐘與人日是粗估。"""
import sys

sys.path.insert(0, ".")
from sdlab import case
from sdlab.stats import table

PER_MIN = 41 / 35                         # INC-08：停 35 分鐘、41 張客服單。那是平日白天，半夜會少很多，所以這是高估
E8 = 30 * 24 * 60 * .001                  # 99.9% 一個月能停幾分鐘（大象四月起）
JOBS = [("每日統計拆桶（約 100 萬列）", 5, 1, 3.5), ("事件舊的那一份，搬去瘦表", 300, 2, 7), ("大店搬去獨立資料庫（假設題）", 180, 8, 25)]


def money(minutes): return minutes * PER_MIN * case.TICKET_COST


def main():
    rows = []
    for name, minutes, off, on in JOBS:
        a, b = off * case.PERSON_DAY + money(minutes), on * case.PERSON_DAY
        rows.append((name, f"{minutes} 分", f"{a:,.0f}", f"{b:,.0f}", f"{(on - off) * case.PERSON_DAY / money(1):,.0f} 分", "放得下" if minutes <= E8 else "放不下"))
    print(f"[停機搬 vs 不停機搬] 停一分鐘算 {PER_MIN:.1f} 張單、{money(1):,.0f} 元；合約 99.9% 一個月 {E8:.0f} 分鐘")
    table(rows, ["搬什麼", "停機", "停機的總價", "不停機的總價", "停多久才打平", "四月後的額度"], right=(1, 2, 3, 4))


if __name__ == "__main__": main()
