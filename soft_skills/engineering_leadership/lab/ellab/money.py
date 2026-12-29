"""人力成本、現金可用月數，以及台灣資遣費與預告期的試算。

法規查證日 2026-12-29（全國法規資料庫）：勞動基準法第 16 條、勞工退休金條例第 12 條、
大量解僱勞工保護法第 2 條。這是教學用的試算，不是法律意見；平均工資怎麼算、
年資怎麼併計、適用哪一種退休制度，都要請法務或勞動主管機關確認。
"""
from .data import finance, people


def loaded_annual(monthly, fin=None):
    f = fin or finance()
    return monthly * f["months_per_year_paid"] * (1 + f["employer_loading"])


def annual_cost(on, fin=None):
    """回傳 (工程人力, 非工程人力, 其他) 的年成本。"""
    f = fin or finance()
    eng = sum(loaded_annual(p["monthly_salary"], f) for p in people(on=on))
    others = sum(v for k, v in f["headcount"].items() if k != "engineering") * loaded_annual(f["avg_monthly_salary_non_engineering"], f)
    return eng, others, sum(f["annual_other_costs"].values())


def runway_months(cash, arr, annual_total):
    burn = (annual_total - arr) / 12
    return float("inf") if burn <= 0 else cash / burn


def years_of_service(hired, end):
    return (end - hired).days / 365.25


def severance_new_system(avg_monthly_wage, years):
    """勞退新制：每滿一年二分之一個月平均工資，未滿一年按比例，最高六個月（勞退條例第 12 條）。"""
    if years < 0:
        raise ValueError("年資不能是負的")
    return avg_monthly_wage * min(years * .5, 6)


def notice_days(years):
    """依勞基法第 11 條或第 13 條但書終止時的預告期間（第 16 條）。未滿三個月沒有規定預告日數。"""
    return 0 if years < .25 else 10 if years < 1 else 20 if years < 3 else 30


def is_mass_layoff(site_headcount, cut_60_days, cut_single_day=0):
    """大量解僱勞工保護法第 2 條第 1 項第 1 款到第 4 款（同一廠場）。第 5 款是整個事業單位，另外判斷。"""
    n, c, s = site_headcount, cut_60_days, max(cut_single_day, 0)
    if n < 30:
        return c > 10
    share, single = (1 / 3, 20) if n < 200 else (1 / 4, 50) if n < 500 else (1 / 5, 80)
    return c > n * share or s > single
