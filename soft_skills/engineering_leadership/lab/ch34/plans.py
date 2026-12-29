"""三個版本的人力計畫：今年多花多少、年底的「一年要花多少」、現金哪個月用完。金額單位在 CSV 裡是萬。"""
import csv
import sys
from pathlib import Path

from money34 import ARR, BURN, CASH, COST, F, W, gap

HERE = Path(__file__).parent
NAMES = ["基準", "收縮", "成長"]
START = F["headcount"]["engineering"]
MONTHS = [f"{y}-{m:02d}" for y in (2027, 2028, 2029) for m in range(1, 13)]


def load(path=HERE / "plans.csv"):
    """任何一格空白、月份打錯、零列都要失敗；漏掉「誰付代價」的計畫不能進算式。"""
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        raise ValueError("計畫是空的")
    for i, r in enumerate(rows, 2):
        empty = [k for k, v in r.items() if not (v or "").strip()]
        if empty:
            raise ValueError(f"第 {i} 列「{r.get('item')}」沒有填：{'、'.join(empty)}")
        if r["start"] not in MONTHS:
            raise ValueError(f"第 {i} 列的月份看不懂：{r['start']}")
        r["people"], r["annual"] = int(r["people"]), float(r["annual"]) * W
    return rows


def path(rows, growth=0.0, start_arr=ARR):
    """逐月現金。growth＝一年的收入成長，每月平均加上去。回傳每月底現金的清單。"""
    cash, out = CASH, []
    for i, m in enumerate(MONTHS):
        cost = (COST + sum(r["annual"] for r in rows if r["start"] <= m)) / 12
        cash += start_arr * (1 + growth * (i + 1) / 12) / 12 - cost
        out.append(cash)
    return out


def runs_out(cash):
    return next((m for m, c in zip(MONTHS, cash) if c < 0), "2029 年以後")


def year_cost(rows, year="2027"):
    """這一年實際多花的錢：從開始的那個月算到十二月。"""
    return sum(r["annual"] * (13 - int(r["start"][5:])) / 12 for r in rows if r["start"][:4] == year)


if __name__ == "__main__":
    rows = load(sys.argv[1]) if len(sys.argv) > 1 else load()
    print("[三個版本]        年底人數  2027 年多花  到年底時「一年多花」  2028-01 每月流出")
    for n in NAMES:
        r = [x for x in rows if x["plan"] == n]
        full = sum(x["annual"] for x in r)
        print(f"  {n}               {START + sum(x['people'] for x in r)}     {year_cost(r)/W:+6,.0f} 萬      {full/W:+6,.0f} 萬            {(BURN + full/12)/W:,.0f} 萬")
    print("[現金哪個月用完]   收入不變   成長 6%   成長 12%")
    for n in NAMES:
        r = [x for x in rows if x["plan"] == n]
        print(f"  {n}            " + "   ".join(runs_out(path(r, g)) for g in (0, .06, .12)))
    print("[離 24 個月還差多少] 用 3/31 的現金，和計畫全部生效之後的流出")
    for n in NAMES:
        r = [x for x in rows if x["plan"] == n]
        c = path(r)[2]
        print(f"  {n}  3/31 現金 {c/W:,.0f} 萬｜收入不變，還要再改善 {gap(c, BURN + sum(x['annual'] for x in r)/12)/W:,.0f} 萬")
    shrink = [x for x in rows if x["plan"] == "收縮"]
    stay = [x for x in shrink if x["kind"] != "離職"]
    print(f"[收縮版的省，來自哪裡] 三位離職不補 {sum(x['annual'] for x in shrink if x['kind'] == '離職')/W:,.0f} 萬、其他 {sum(x['annual'] for x in stay)/W:+,.0f} 萬 → 如果沒有人離職，一年反而多花 {sum(x['annual'] for x in stay)/W:,.0f} 萬")
    add = sum(x["annual"] for x in rows if x["plan"] == "成長" and x["kind"] == "加人")
    each = F["avg_annual_contract"]
    print(f"[成長版要換到什麼] 多兩位一年 {add/W:,.0f} 萬＝{add/each:.1f} 家平均客戶的年費；七月到職、九個月後才開始收到錢，中間先墊 {add*9/12/W:,.0f} 萬")
