"""每週一次訪談的成本與累積。每人每日 NT$8,000 是案例設定，套用到三個角色是本章的假設。"""
people, minutes, weeks = 3, 45, 12
days = people * minutes / 60 / 8
print(f"每週：{people} 人 × {minutes} 分鐘 = {days:.2f} 人日，NT${days * 8000:,.0f}")
print(f"{weeks} 週：{days * weeks:.1f} 人日，累積 {weeks} 位受訪者")
for p in (0.31, 0.15, 0.05):
    print(f"  每人有 {p:.0%} 機率提到的事：一次訪 5 人聽到的機率 {1 - (1 - p) ** 5:.0%}，{weeks} 週後 {1 - (1 - p) ** weeks:.0%}")
