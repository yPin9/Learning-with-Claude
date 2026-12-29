"""Final 的數字，每個有編號：uv run python final/figures.py [F03 ...]
現金與缺口一律寫哪一天。從 finance.json、人事表、工作紀錄、承諾紀錄與 scenario/ 算出來；全部是虛構或假設。"""
import csv
import sys
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(HERE)] + [str(LAB / d) for d in ("practice-e", "ch38", "ch34", "ch30", "ch42", "ch24")] + [str(LAB)]
from base38 import BURN, CASH, F, STAFF, STAFF_ALL, W, after, cash_if_nothing, gap      # noqa: E402
from ellab.money import loaded_annual as loaded                                          # noqa: E402
from ellab.data import TEAMS, between, rows                                              # noqa: E402
from ellab.stats import pct                                                              # noqa: E402
from record import C, ratio                                                              # noqa: E402

TODAY, BOARD, END = date(2027, 4, 7), date(2027, 4, 23), date(2027, 7, 2)
HOLIDAYS = {date(2027, 4, d) for d in (3, 4, 5, 6, 30)} | {date(2027, 6, 9)}
P50 = 36                                                         # 詩涵與宗翰抓的：從 4/26 開工，五成把握要幾個工作天
SHARE, PLATFORM = .3, .6                                         # L5：產品隊讓出功能的三成；平台隊用功能加還債的六成（假設）
workday = lambda d: d.weekday() < 5 and d not in HOLIDAYS


def add_days(start, n):
    """從 start 當天算第 1 天，第 n 個工作天是哪一天。"""
    d = start
    while True:
        n -= workday(d)
        if n <= 0: return d
        d += timedelta(1)


@lru_cache
def caps():
    """四到六月各隊拿得出來的人日；底數是 2026 下半年做完的工作。"""
    done = between(rows("work_items"), "finished", datetime(2026, 7, 1), datetime(2027, 1, 1))
    s = lambda t, *kinds: sum(x["est_days"] for x in done if x["team"] == t and x["type"] in kinds) / 2
    return {t: round(s(t, "功能", "技術債") * PLATFORM if t == "平台隊" else s(t, "功能") * SHARE) for t in TEAMS}


def bill():
    with open(HERE / "scenario/ai_bill.csv", encoding="utf-8", newline="") as f: return {(r["month"], r["part"]): r for r in csv.DictReader(f)}


def table():
    k, b, biz = caps(), bill(), [r for r in C if r["dept"] == "業務"]
    month = lambda m: sum(float(r["wan"]) for (x, _), r in b.items() if x == m)
    more = month("2027-03") - month("2027-01")
    job = {m: b[m, "夜間排程重審"] for m in ("2027-01", "2027-03")}
    c3, c6, p80 = cash_if_nothing(2027, 3), cash_if_nothing(2027, 6), round(P50 * pct([ratio(r) for r in C], 80))
    return [
        ("現金：三個日期，三種缺口（什麼都不做）", [
            ("F01", "2026-12-31 的現金", CASH / W, "萬", 0), ("F02", "用 12/31 的現金，離 24 個月一年還差", gap(CASH) / W, "萬", 0),
            ("F03", "2027-03-31 的現金", c3 / W, "萬", 0), ("F04", "用 3/31 的現金，一年還差", gap(c3) / W, "萬", 0),
            ("F05", "2027-06-30 的現金（董事會要的那一天）", c6 / W, "萬", 0), ("F06", "用 6/30 的現金，一年還差", gap(c6) / W, "萬", 0),
            ("F07", "用 6/30 的現金，撐幾個月", c6 / BURN, "個月", 1), ("F08", "每月淨流出", BURN / W, "萬", 0)]),
        ("人", [("F09", "工程部人數（含主管、你和振宇）", F["headcount"]["engineering"], "人", 0), ("F10", "工程師，不含主管", len(STAFF), "人", 0),
                ("F11", "凌晨只有一個人會的領域（共 23 塊）", after(())[1], "塊", 0), ("F12", "全公司人數", STAFF_ALL, "人", 0),
                ("F13", "大量解僱門檻：60 日內超過幾位（另一條是單日超過 20 位）", STAFF_ALL // 3, "人", 0), ("F14", "渡口自己訂的線：60 日內幾位以上就照 60 天做", -(-STAFF_ALL // 20), "人", 0)]),
        ("四到六月拿得出來的人日", [(f"F{15 + i}", t, k[t], "人日", 0) for i, t in enumerate(TEAMS)]),
        ("岬角", [("F20", f"五成把握要的工作天（{add_days(date(2027, 4, 26), P50)}）", P50, "天", 0), ("F21", f"八成把握，用 24 筆舊帳的倍數（{add_days(date(2027, 4, 26), p80)}）", p80, "天", 0),
                 ("F22", "業務答應的日期，過去準時的比例（1/12）", 100 * sum(r["actual_days"] <= r["promised_days"] for r in biz) / len(biz), "%", 0)]),
        ("AI 帳單", [("F23", "三月是一月的幾倍", month("2027-03") / month("2027-01"), "倍", 1), ("F24", "多出來的錢，有多少是夜間排程", 100 * (float(job["2027-03"]["wan"]) - float(job["2027-01"]["wan"])) / more, "%", 0),
                    ("F25", "三月平均一個變更被重審幾次", int(job["2027-03"]["runs"]) / int(job["2027-03"]["changes"]), "次", 1), ("F26", "照三月的用法，一年比一月的水準多花", more * 12, "萬", 0)])]


@lru_cache
def values(): return {r[0]: r[2] for _, rs in table() for r in rs}


if __name__ == "__main__":
    want = sys.argv[1:]
    if bad := [w for w in want if w not in values()]: print(f"沒有這個編號：{'、'.join(bad)}"); sys.exit(2)
    for title, rs in table():
        if rs := [r for r in rs if not want or r[0] in want]: print(f"[{title}]")
        for code, name, v, unit, d in rs: print(f"  {code}  {name}  {v:,.{d}f} {unit}")
