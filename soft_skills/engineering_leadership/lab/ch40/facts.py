"""給董事會的數字，全部從資料重算一次。一個數字一列，全公司只用這一份。"""
import sys
from datetime import datetime as D
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parent / "ch34")]
from ellab.data import T2, T3, between, hours, rows
from ellab.stats import median
from freeze import AREAS, after
from money34 import BURN, CASH, W, gap

Y = D(2026, 1, 1)


def facts():
    inc = {x["incident_id"]: x for x in rows("incidents")}
    big = [x for x in inc.values() if int(x["severity"]) == 1]
    com = [x for x in rows("commitments") if x["made"] >= Y]
    ship = lambda a, b: median(hours(x["opened"], x["deployed"]) for x in between(rows("prs"), "deployed", a, b) if x["team"] == "派車隊")
    on = lambda k: sum(float(x["actual_days"]) <= float(x[k]) for x in com)
    late = [x for x in com if float(x["actual_days"]) > float(x["promised_days"])]
    m = lambda i, k: int(inc[i][k])
    return {
        "1": ("一級事故", [sum(x["start"] >= Y for x in big)], f"2025 下半年 {sum(x['start'] < Y for x in big)} 次"),
        "2": ("4/16 排不了車", [m("INC-16", "customers"), m("INC-16", "mitigated_min")], "其他一級事故 87～134 分鐘"),
        "3": ("10/19 中斷", [m("INC-25", "customers"), m("INC-25", "mitigated_min")], "同上"),
        "4": ("答應客戶的日期、準時、晚、晚的裡面沒先問工程", [len(com), on("promised_days"), len(late), sum(not int(x["asked_engineers_first"]) for x in late)], f"照工程較有把握的日期答應，會準時 {on('eng_p90_days')} 個"),
        "5": ("派車隊寫好到上線（小時）", [round(ship(T2, T3))], f"上半年 {ship(Y, T2):.0f}"),
        "6": ("只有一個人會的領域", [len(AREAS), after(())[1]], "目標：0"),
        "7": ("十二月底的現金（萬）、撐幾個月、目標、一年要改善（萬）", [round(CASH / W), round(CASH / BURN, 1), 24, round(gap(CASH) / W)], "董事會 2026-12-18 的要求"),
    }


if __name__ == "__main__":
    for k, (name, v, cmp) in facts().items():
        print(f"[{k}] {name}：{'、'.join(f'{x:,}' for x in v)}｜比較：{cmp}")
