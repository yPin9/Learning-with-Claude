"""信封一看得到的數字：工作量、薪資帶、三個級別的年成本。只用 2026-08-07 以前的資料。"""
import sys
from collections import Counter
from datetime import datetime as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.data import AI_DAY, between, people, rows     # noqa: E402
from ellab.delivery import reviewer_share                # noqa: E402
from ellab.money import loaded_annual                    # noqa: E402

A, B = AI_DAY, D(2026, 8, 7)
BAND = {r["level"]: r for r in rows("ladder")}


def load_facts():
    done = [x for x in between(rows("work_items"), "finished", A, B) if x["team"] == "派車隊"]
    prs = [p for p in between(rows("prs"), "opened", A, B) if p["team"] == "派車隊"]
    wrote = Counter(p["author"] for p in prs)["P04"] / len(prs)
    return dict(寫=round(100 * wrote), 審=round(100 * dict(reviewer_share(prs))["P04"]), 插單=round(100 * sum(x["type"] == "插單" for x in done) / len(done)))


def cost(level):
    """這一級的年成本範圍，萬元。"""
    return tuple(round(loaded_annual(BAND[level][k]) / 1e4) for k in ("band_low", "band_high"))


if __name__ == "__main__":
    f = load_facts()
    print(f"[派車隊 05-18～08-06] 承恩寫了 {f['寫']}%、審查 {f['審']}%；插單占完成件數 {f['插單']}%")
    print("[補哪一級] 月薪帶｜年成本（含雇主負擔的假設）")
    for lv in ("E3", "E4", "E5"): print(f"  {lv}  {BAND[lv]['band_low']:,}～{BAND[lv]['band_high']:,}｜{cost(lv)[0]}～{cost(lv)[1]} 萬")
    print("[已經在隊上的人] 待滿兩年，9 月 21 日在職")
    for lv in ("E4", "E5"):
        pay = sorted(p["monthly_salary"] for p in people(on=D(2026, 9, 21)) if p["level"] == lv and (D(2026, 9, 21) - p["hired"]).days > 730)
        print(f"  {lv}  {len(pay)} 位，{pay[0]:,}～{pay[-1]:,}，帶內位置 {pay[0] / BAND[lv]['band_mid']:.2f}～{pay[-1] / BAND[lv]['band_mid']:.2f}")
