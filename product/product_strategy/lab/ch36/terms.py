"""把日期、把握和罰則放在同一張表：完整串接答應哪一天，晚了要付多少。排程沿用 Ch 25。"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ch25"))
from plan import BY_DUE, LIMIT, data, date, draw, finish, items, np, ontime, workday
from pslib.fmt import pct, table

CARE = 19; A, B = (5., 8., 13.), (7., 10., 17.)                               # 維運人週、匯出版、第二段：全部照 Ch 25
W = draw([*items.index, "A", "B"], weeks={"A": A, "B": B})
print("[合約現在寫的] 2027-03-31 完整串接，做不到可終止合約")
for t, order in (("照到期日排", BY_DUE), ("它最先開工", ["RM-01", *[i for i in BY_DUE if i != "RM-01"]])): print(f"  {t}：準時 {ontime(finish(order, W, CARE))[0]['C-01']:.0%}")
first = finish(["A", "RM-03", "RM-02", "RM-13"], W, CARE)["A"]; gate = workday("2027-03-08")          # 3/9 看過第一次發薪才開工
done = {k: gate + np.ceil(W["B"] * k / (LIMIT / 5)) for k in (1.0, 1.5)}; FEE = 42_000
print(f"[分兩段] 匯出版 2/26 前交：{(first <= workday('2027-02-26')).mean():.0%}；每件都要一倍半人週時 {(finish(['A', 'RM-03', 'RM-02', 'RM-13'], {k: v * 1.5 for k, v in W.items()}, CARE)['A'] <= workday('2027-02-26')).mean():.0%}")
print("[第二段] 3/9 開工，做到自動為止；晚了每滿一個月或不足一個月，減收一成月費"); rows = []
for d in ("2027-04-15", "2027-04-30", "2027-05-14", "2027-05-31", "2027-06-30"):
    late = {k: np.ceil(np.maximum(0, v - workday(d)) / 21) for k, v in done.items()}
    rows.append([d[5:], *[pct((v == 0).mean(), 0) for v in late.values()], *[f"{(v * FEE * .1).mean():,.0f}" for v in late.values()]])
table(rows, ["答應的日期", "準時", "準時（一倍半）", "平均要減收", "平均要減收（一倍半）"])
print(f"[八成的日子] {date(np.quantile(done[1.0], .8))}；一倍半時 {date(np.quantile(done[1.5], .8))}")
wait = workday("2027-04-09"); d2 = {k: wait + np.ceil(W["B"] * k / (LIMIT / 5)) for k in done}
print("[如果等 4/9 判讀完才開工] " + "；".join(f"{d[5:]} 前做完 {pct((d2[1.0] <= workday(d)).mean(), 0)}（一倍半 {pct((d2[1.5] <= workday(d)).mean(), 0)}）" for d in ("2027-05-31", "2027-06-30")))
print(f"[如果 4/9 決定不做第二段] 六到八月減收合計 {FEE * .1 * 3:,.0f} 元，八月底起對方可以終止")
