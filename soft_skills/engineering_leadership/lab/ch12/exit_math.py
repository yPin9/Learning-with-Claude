"""預告、通報、資遣費試算。三位都是虛構的，不是俊傑，也不是渡口任何人。

教學試算，不是法律意見。條文查證日 2026-12-29：勞基法第 16 條、勞退條例第 12 條、就服法第 33 條、施行細則第 9 條。
「平均工資」是終止前六個月工資總額除以總日數（勞基法第 2 條），獎金津貼算不算要看性質；這裡先用月薪代替。
"""
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.money import notice_days, severance_new_system, years_of_service

CASES = [("甲", date(2026, 3, 2), 70_000), ("乙", date(2024, 7, 1), 95_000), ("丙", date(2013, 5, 2), 120_000)]
LAST_DAY = date(2026, 10, 30)

if __name__ == "__main__":
    print(f"假設最後工作日都是 {LAST_DAY}，全部年資適用勞退新制")
    for name, hired, wage in CASES:
        y = years_of_service(hired, LAST_DAY)
        n = notice_days(y)
        pay = severance_new_system(wage, y)
        cap = "，碰到六個月上限" if y * .5 > 6 else ""
        print(f"{name}  年資 {y:.1f} 年｜月平均工資 {wage:,}")
        print(f"   預告 {n} 天 → 最晚 {LAST_DAY - timedelta(days=n)} 通知；沒預告足要補那幾天的工資")
        print(f"   就服通報最晚 {LAST_DAY - timedelta(days=10)}｜資遣費 {pay:,.0f}（{min(y * .5, 6):.2f} 個月{cap}），最晚 {LAST_DAY + timedelta(days=30)} 發給")
