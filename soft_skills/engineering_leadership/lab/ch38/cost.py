"""三種規模的裁減：省多少、先付多少、第幾個月才打平、離 24 個月還差多少。

這裡只有人數和平均值，沒有名單。金額用月薪估「平均工資」：低的那個只算月薪，高的那個把兩個月獎金攤進去，實際要看獎金性質。
"""
from base38 import *

NOTIFY = date(2027, 4, 12)
OTHER_PAY, OTHER_YEARS = F["avg_monthly_salary_non_engineering"], 3.0     # 其他部門年資是假設
LEAVE_DAYS, HELP = 7, 30_000                                             # 沒休完的特休、轉職協助，每人，假設
PLANS = [("甲", "只從工程出", 9, 0), ("乙", "全公司，人數少", 4, 8), ("丙", "全公司，人數多，同一天", 8, 14)]
ENG_PAY = sum(p["monthly_salary"] for p in STAFF) / len(STAFF)


def leaving(eng, other, last, bonus=True):
    """離開時一次要付的錢：資遣費、沒休完的特休、轉職協助。"""
    end = datetime(last.year, last.month, last.day)
    eng_years = [years_of_service(p["hired"], end) for p in STAFF]
    k = 14 / 12 if bonus else 1
    sev = lambda pay, ys: sum(severance_new_system(pay * k, y) for y in ys) / len(ys)
    s = eng * sev(ENG_PAY, eng_years) + other * sev(OTHER_PAY, [OTHER_YEARS])
    return s, s + (eng * ENG_PAY + other * OTHER_PAY) / 30 * LEAVE_DAYS + (eng + other) * HELP


def run(eng, other):
    n = eng + other
    mass = is_mass_layoff(STAFF_ALL, n, n)
    last = NOTIFY + timedelta(60)                       # 沒到門檻也照 60 天：渡口自訂的規則，不是法律的最低要求
    save = (eng * loaded_annual(ENG_PAY) + other * loaded_annual(OTHER_PAY)) / 12        # 每月
    low, _ = leaving(eng, other, last, bonus=False)
    sev, once = leaving(eng, other, last)
    notice = (last - NOTIFY).days / 30 * (eng * ENG_PAY + other * OTHER_PAY)
    total, path = 0, []
    for y, m in MONTHS:
        end = month_end(y, m)
        if end > last:
            total += save * (min((end - last).days / end.day, 1))
        if (y, m) == (last.year, last.month + 1):                                        # 三十日內發給，算在下個月
            total -= once
        path.append(((y, m), total))
    even = next(ym for ym, t in path if t > 0 and ym > (last.year, last.month))
    return dict(n=n, mass=mass, last=last, save=save, sev=(low, sev), once=once, notice=notice, path=dict(path), even=even)


if __name__ == "__main__":
    print(f"[起點] 全公司 {STAFF_ALL} 人；工程師平均月薪 {ENG_PAY:,.0f}，其他部門 {OTHER_PAY:,}；假設 {NOTIFY} 告知、六十天後離開，不代表已決定要做")
    print(f"[門檻] 60 日內超過 {STAFF_ALL//3} 人，或單日超過 20 人，就是大量解僱（30～199 人的廠場）")
    for tag, name, e, o in PLANS:
        r = run(e, o)
        print(f"{tag}（{name}）：工程 {e}、其他 {o}，共 {r['n']} 位｜{'達到大量解僱門檻' if r['mass'] else '沒有到大量解僱門檻'}｜最後工作日 {r['last']}")
        print(f"   一年少付 {r['save']*12/W:,.0f} 萬｜這 60 天照付的工資 {r['notice']/W:,.0f} 萬｜資遣費 {r['sev'][0]/W:,.0f}～{r['sev'][1]/W:,.0f} 萬｜離開時一次付出 {r['once']/W:,.0f} 萬")
        q = {m: r['path'][(2027, m)] / W for m in (6, 7, 9, 12)}
        print("   和什麼都不做比，累計現金：" + "、".join(f"{m} 月底 {v:+,.0f}" for m, v in q.items()) + f" 萬｜{r['even'][0]}-{r['even'][1]:02d} 才開始是正的")
        c = cash_if_nothing(2027, 9) + r["path"][(2027, 9)]
        burn = BURN - r["save"]
        print(f"   9 月底現金 {c/W:,.0f} 萬、{c/burn:.1f} 個月｜離 24 個月，一年還差 {gap(c, burn)/W:,.0f} 萬")
    c = cash_if_nothing(2027, 9)
    print(f"[對照] 什麼都不做：9 月底現金 {c/W:,.0f} 萬、{c/BURN:.1f} 個月｜還差 {gap(c)/W:,.0f} 萬")
