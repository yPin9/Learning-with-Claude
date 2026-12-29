"""把 budget.csv 換算成人數、現金與功能：uv run python practice-e/plan.py 資料夾

金額與人日來自 scenario/menu.csv；自己加的項目寫在同一個資料夾的 own.csv。
假設：新人到職滿三個月才開始做完工作；離職與策略用掉的人日，全部從功能扣（修錯和插單不會因為人少而變少）。
"""
import csv
import sys
from pathlib import Path

from facts import BURN, CASH, COST, FEATURE, HERE, MARCH, PER_HEAD, F, W, gap

PLANS = ["基準", "收縮", "成長"]
MONTHS = [f"{y}-{m:02d}" for y in (2027, 2028, 2029) for m in range(1, 13)]
BUDGET, MENU = ["plan", "id", "serves", "who_bears", "told"], ["id", "item", "kind", "start", "people", "annual", "once", "days", "undo", "note"]


def read(path, cols):
    with open(path, encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        if r.fieldnames != cols: raise ValueError(f"{Path(path).name} 的欄位要是 {','.join(cols)}")
        rows = list(r)
    if not rows: raise ValueError(f"{Path(path).name} 沒有任何一列")
    for i, x in enumerate(rows, 2):
        if None in x or None in x.values(): raise ValueError(f"{Path(path).name} 第 {i} 列的欄數不對；內容裡的逗號請用全形")
    return rows


def menu(folder=None):
    """回傳 {編號: 項目}；folder 裡有 own.csv 就一起讀。"""
    rows = read(HERE / "scenario/menu.csv", MENU)
    if folder and (own := Path(folder) / "own.csv").exists(): rows += read(own, MENU)
    out = {}
    for r in rows:
        if r["id"] in out: raise ValueError(f"{r['id']} 出現兩次")
        if r["start"] not in MONTHS: raise ValueError(f"{r['id']} 的開始月份看不懂：{r['start']}")
        try: out[r["id"]] = dict(r, people=int(r["people"]), **{k: float(r[k]) for k in ("annual", "once", "days")})
        except ValueError: raise ValueError(f"{r['id']} 的人數、金額或人日不是數字") from None
    return out


def left(start, wait=0):
    """從 start 起、過了 wait 個月，到 2027 年 12 月還有幾個月。"""
    return max(0, 12 - MONTHS.index(start) - wait)


def total(items):
    """一個版本的帳。金額單位是萬，人日是四到十二月。"""
    s = lambda k, xs=items: sum(x[k] for x in xs)
    full, once = s("annual"), s("once")
    after = BURN + full * W / 12
    gone = sum(-x["people"] * left(x["start"]) for x in items if x["people"] < 0)
    came = sum(x["people"] * left(x["start"], 3) for x in items if x["people"] > 0)
    lost = s("days") + (gone - came) * PER_HEAD
    return {"年底": F["headcount"]["engineering"] + sum(x["people"] for x in items if x["start"] <= "2027-12"),
            "今年": sum(x["annual"] * left(x["start"]) / 12 for x in items) + once, "一年": full,
            "沒有人走": s("annual", [x for x in items if x["kind"] not in ("離職", "補人")]),
            "還差三月": gap(MARCH - once * W, after) / W, "還差十二月": gap(CASH - once * W, after) / W,
            "人日": s("days"), "少做": lost, "功能少": 100 * lost / (FEATURE)}


def runs_out(items, growth=0.0):
    cash = CASH
    for i, m in enumerate(MONTHS):
        cost = COST / 12 + sum(x["annual"] * W / 12 for x in items if x["start"] <= m) + sum(x["once"] * W for x in items if x["start"] == m)
        cash += F["arr"] * (1 + growth * (i + 1) / 12) / 12 - cost
        if cash < 0: return m
    return "2029 年以後"


def load(folder):
    """回傳 ({版本: [列]}, 全部項目)。列＝budget.csv 的五欄。"""
    items, out = menu(folder), {p: [] for p in PLANS}
    for i, r in enumerate(read(Path(folder) / "budget.csv", BUDGET), 2):
        if r["plan"] not in out: raise ValueError(f"budget.csv 第 {i} 列的版本要是 {'、'.join(PLANS)}，不是「{r['plan']}」")
        if r["id"] not in items: raise ValueError(f"budget.csv 第 {i} 列的「{r['id']}」不在 menu.csv，也不在 own.csv")
        out[r["plan"]].append(r)
    return out, items


if __name__ == "__main__":
    if len(sys.argv) != 2: print("用法：plan.py 資料夾"); sys.exit(2)
    try: plans, items = load(sys.argv[1])
    except (OSError, ValueError) as e: print(f"{sys.argv[1]}：算不出來。{e}"); sys.exit(2)
    pick = {p: [items[r["id"]] for r in plans[p]] for p in PLANS}
    print("        年底人數  今年多花  一年多花  沒有人走的話  還差(3/31 現金)  還差(12/31 現金)  策略人日  功能少")
    for p in PLANS:
        t = total(pick[p])
        print(f"  {p}    {t['年底']} 人  {t['今年']:+6,.0f} 萬 {t['一年']:+6,.0f} 萬  {t['沒有人走']:+8,.0f} 萬  {t['還差三月']:11,.0f} 萬  {t['還差十二月']:12,.0f} 萬  {t['人日']:6.0f}    {t['功能少']:3.0f}%")
    print("  現金哪個月用完（收入不變／成長 6%／成長 12%）")
    for p in PLANS: print(f"  {p}    " + "／".join(runs_out(pick[p], g) for g in (0, .06, .12)))
