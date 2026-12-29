"""練習 E 的數字，每個有編號：uv run python practice-e/facts.py [F07 ...]
從 finance.json、人事表、工作紀錄和 Ch 22 的領域清單算出來；全部是虛構或假設。"""
import itertools
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "ch34"), str(HERE.parent / "ch30"), str(HERE.parent)]
from capacity import half                                          # noqa: E402  2026 下半年做完的人日
from ellab.money import annual_cost, loaded_annual                 # noqa: E402
from freeze import STAFF, after                                    # noqa: E402  31 位工程師、領域清單
from money34 import BURN, CASH, COST, ENG, F, T3, W, gap           # noqa: E402

DONE = half()
PER_HEAD = sum(DONE.values()) / 6 / len(STAFF)                     # 一位工程師一個月做完幾人日
FEATURE = DONE["功能"] * 1.5                                       # 四到十二月，九個月
MARCH = CASH - 3 * BURN
COMMIT = 900 * .88                                                 # S08：承諾用量 900 萬，打 88 折，單位是萬


def table():
    one = [after(c) for c in itertools.combinations([p["person_id"] for p in STAFF], 3)]
    pay = [loaded_annual(p["monthly_salary"]) for p in STAFF]
    cloud, tools = F["annual_other_costs"]["cloud"], F["annual_other_costs"]["tools_and_ai"]
    return [
        ("現金，兩種口徑", "F01", "2026-12-31 的現金", CASH / W, "萬"), ("現金，兩種口徑", "F02", "每月淨流出", BURN / W, "萬"),
        ("現金，兩種口徑", "F03", "用 12/31 的現金，撐幾個月", CASH / BURN, "個月"), ("現金，兩種口徑", "F04", "用 12/31 的現金，離 24 個月還差（一年）", gap(CASH) / W, "萬"),
        ("現金，兩種口徑", "F05", "2027-03-31 的現金，什麼都不做", MARCH / W, "萬"), ("現金，兩種口徑", "F06", "用 3/31 的現金，撐幾個月", MARCH / BURN, "個月"),
        ("現金，兩種口徑", "F07", "用 3/31 的現金，離 24 個月還差（一年）", gap(MARCH) / W, "萬"), ("現金，兩種口徑", "F08", "每晚一個月，缺口多", BURN / 24 * 12 / W, "萬"),
        ("人", "F09", "工程部人數（含主管、你和振宇）", F["headcount"]["engineering"], "人"), ("人", "F10", "工程師，不含主管", len(STAFF), "人"),
        ("人", "F11", "一位工程師一年的平均成本", sum(pay) / len(pay) / W, "萬"), ("人", "F12", "只有一個人會的領域（共 23 塊）", after(())[1], "塊"),
        ("人", "F13", "隨機走三位，至少一塊沒有人會", 100 * sum(c[0] > 0 for c in one) / len(one), "%"),
        ("錢", "F14", "工程人力一年", ENG / W, "萬"), ("錢", "F15", "雲端一年", cloud / W, "萬"), ("錢", "F16", "工具與 AI 一年", tools / W, "萬"),
        ("錢", "F17", "雲端承諾：不管用多少，一年固定付", COMMIT, "萬"),
        ("時間", "F18", "一位工程師一個月做完的工作", PER_HEAD, "人日"), ("時間", "F19", "四到十二月做得完的功能（31 位，照去年下半年）", FEATURE, "人日"),
        ("時間", "F20", "去年下半年還債的工作", DONE["技術債"], "人日"),
    ]


@lru_cache
def values():
    return {code: v for _, code, _, v, _ in table()}


if __name__ == "__main__":
    want, known, cur = sys.argv[1:], values(), None
    if bad := [w for w in want if w not in known]:
        print(f"沒有這個編號：{'、'.join(bad)}"); sys.exit(2)
    for sec, code, name, v, unit in table():
        if want and code not in want: continue
        if sec != cur: print(f"[{sec}]"); cur = sec
        print(f"  {code}  {name}  {v:,.{1 if unit in ('個月',) or (unit == '人日' and v < 100) else 0}f} {unit}")
