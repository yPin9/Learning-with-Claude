"""把分數換成人日與錢，再把「選錯了要多少錢才回得來」放進去。
人日全部是本章示範用的假設（低、中、高），要由動手的人改。單價來自 data/prices.csv，也是虛構的。"""
import random
import sys

sys.path.insert(0, ".")
from sdlab import case, costs
from sdlab.stats import table

MONTHS = 36; DAY = case.PERSON_DAY
messages = (case.PARCELS_PER_MONTH + case.ELEPHANT["parcels_per_month"]) * case.NOTICES_PER_PARCEL / 1e6
#             建置人日        每年維運人日    每月費用                        離開人日
OPTIONS = {"資料庫表": ((5, 8, 14), (2, 4, 8), 0, (4, 6, 10)),
           "代管佇列": ((11, 16, 26), (5, 8, 14), messages * costs.price("queue"), (6, 10, 18)),
           "串流平台": ((24, 35, 60), (18, 30, 45), 2 * costs.price("app.server"), (15, 25, 45))}


def three_years(name, pick):
    build, ops, fee, _ = OPTIONS[name]; return (pick(build) + pick(ops) * MONTHS / 12) * DAY + fee * MONTHS


def mid(x): return x[1]


def switch_at(month, exit_days=None, first="資料庫表", then="代管佇列"):
    """先用 first，第 month 個月換成 then，36 個月的總成本。"""
    b1, o1, f1, x1 = OPTIONS[first]; b2, o2, f2, _ = OPTIONS[then]; left = MONTHS - month
    return (mid(b1) + mid(o1) * month / 12 + (mid(x1) if exit_days is None else exit_days) + mid(b2) + mid(o2) * left / 12) * DAY + f1 * month + f2 * left


def break_even(month, exit_days=None):
    """「會在第 month 個月換掉」的機率高過多少，就該一開始直接選代管佇列。"""
    stay, direct = three_years("資料庫表", mid), three_years("代管佇列", mid)
    return (direct - stay) / ((direct - stay) + (switch_at(month, exit_days) - direct))


def main():
    rng = random.Random(case.SEED); draw = lambda x: rng.triangular(x[0], x[2], x[1])
    wins = dict.fromkeys(OPTIONS, 0)
    for _ in range(10_000): t = {o: three_years(o, draw) for o in OPTIONS}; wins[min(t, key=t.get)] += 1
    print("[三年總成本，還沒算離開]")
    table([(o, mid(b), mid(p), f"{f:,.0f}", mid(x), f"{three_years(o, mid) / 1e4:,.0f} 萬", f"{wins[o] / 10_000:.0%}") for o, (b, p, f, x) in OPTIONS.items()],
          ["選項", "建置人日", "維運人日／年", "月費", "離開人日", "三年 NT$", "估計晃動時最便宜"], right=range(1, 7))
    print(f"[先用資料庫表，之後才換代管佇列] 一開始就選代管：{three_years('代管佇列', mid) / 1e4:.0f} 萬；一直用表：{three_years('資料庫表', mid) / 1e4:.0f} 萬")
    table([(f"第 {m} 個月換", f"{switch_at(m) / 1e4:.0f} 萬", *(f"{break_even(m, x):.0%}" for x in (3, 6, 30))) for m in (6, 12, 18, 24)],
          ["", "三年總成本", "離開要 3 人日", "6 人日", "30 人日"], right=range(1, 5))
    print("  右邊三欄：你認為「到時一定會換」的機率要高過這個數字，才值得一開始就選代管佇列")


if __name__ == "__main__": main()
