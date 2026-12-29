"""一個人一年多少錢；18% 是什麼；名冊和帳對不對得上；今年花的錢和一年的錢。"""
from money34 import COST, ENG, F, NONPAY, OTHER, T3, W, loaded_annual, people

LABOR_CAP = 45_800          # 勞保月投保薪資最高一級（2027 年）
RATE = {"勞保＋就保": (.13, .70), "健保": (.0517, .60)}      # 費率、雇主負擔
FAMILY = 1.56               # 健保：本人加平均眷口 0.56 人
PENSION = .06


def burden(monthly):
    """每個月薪水之外，雇主依法要付的（粗算：不查分級表、不含職災與補充保費）。"""
    ins = min(monthly, LABOR_CAP) * RATE["勞保＋就保"][0] * RATE["勞保＋就保"][1]
    nhi = monthly * RATE["健保"][0] * RATE["健保"][1] * FAMILY
    return ins, nhi, monthly * PENSION


if __name__ == "__main__":
    print(f"[年成本] {COST/W:,.0f} 萬＝工程人力 {ENG/W:,.0f}＋其他部門人力 {OTHER/W:,.0f}＋非人事 {NONPAY/W:,.0f}")
    mine = ENG + F["annual_other_costs"]["cloud"] + F["annual_other_costs"]["tools_and_ai"]
    print(f"[你管得到的] 工程人力＋雲端＋工具 {mine/W:,.0f} 萬，占全公司 {mine/COST:.0%}")
    print("[同一個人的四個數字] 冠廷，E4")
    m = next(p["monthly_salary"] for p in people(on=T3) if p["name"] == "冠廷")
    print(f"  月薪 {m:,}｜乘 12：{m*12/W:.0f} 萬｜乘 14：{m*14/W:.0f} 萬｜再加 18%：{loaded_annual(m)/W:.0f} 萬")
    print("[18% 從哪來] 每月雇主負擔，占月薪")
    for who, s in (("其他部門平均", F["avg_monthly_salary_non_engineering"]), ("冠廷", m), ("P31，E5", 140_000)):
        a, b, c = burden(s)
        print(f"  {who:8s} {s:>7,}：勞就保 {a:,.0f}＋健保 {b:,.0f}＋勞退 {c:,.0f} ＝ {a+b+c:,.0f}（{(a+b+c)/s:.1%}）")
    zhen = next(p["monthly_salary"] for p in people(on=T3) if p["name"] == "振宇")
    you = next(p["monthly_salary"] for p in people(on=T3) if p["name"] == "你")
    low = 195_500
    a, b = loaded_annual(zhen) * .8 / W, loaded_annual(low - you) / W
    print("[名冊沒更新的兩列]（顧問按五分之一、你按 M3 薪資帶下緣，都是假設）")
    print(f"  振宇還照全職算，多 {a:.0f} 萬｜你還照團隊主管算，少 {b:.0f} 萬｜合計多算 {a-b:.0f} 萬")
    print("[一位 E3 十月一日到職] 月薪 91,000")
    y = loaded_annual(91_000) / W
    print(f"  2027 年只花 {y/4:.0f} 萬，2028 年起每年 {y:.0f} 萬")
