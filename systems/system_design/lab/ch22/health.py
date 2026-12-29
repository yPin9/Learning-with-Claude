"""每天早上九點的物流商健康表：每一種壞法都要有一欄會變紅。資料是手寫的虛構範例。
門檻是起點，要用自己的歷史資料調。少了一家的資料，本身就是紅的。"""
import csv
import sys

sys.path.insert(0, ".")
from sdlab import costs, doc

PULL = {r["carrier"]: r["pull"] for r in costs.read("carriers.csv")}
MAX_AGE = {"API": 30, "檔案": 26 * 60}             # 多久沒有成功拿到資料算異常：API 兩班，檔案一天多一點


def check(rows, name="物流商健康表"):
    r = doc.Report(name); seen = {x["carrier"] for x in rows}
    if not rows: return r
    for c in PULL: r.need(c in seen, f"{c}：今天沒有資料。不是「沒事」，是沒人知道")
    for x in rows:
        c, n = x["carrier"], {k: float(v) for k, v in x.items() if k != "carrier"}; ratio = n["events"] / n["same_day_last_week"]
        r.need(n["last_ok_min"] <= MAX_AGE[PULL[c]], f"{c}：{n['last_ok_min']:.0f} 分鐘沒有成功拿到資料")
        r.need(.7 <= ratio <= 1.5, f"{c}：筆數是上週同一天的 {ratio:.0%}")
        r.need(n["failed_pct"] <= 5, f"{c}：{n['failed_pct']:.0f}% 的呼叫失敗或被限流")
        r.need(n["unknown_pct"] <= 1, f"{c}：{n['unknown_pct']:.0f}% 的狀態看不懂")
        r.need(n["seen_before_pct"] <= 2, f"{c}：{n['seen_before_pct']:.0f}% 的內容以前收過")
    return r


if __name__ == "__main__":
    with open("ch22/health.csv", encoding="utf-8", newline="") as f: rows = list(csv.DictReader(f))
    code = check(rows).finish(); assert code == 1
    assert check([x for x in rows if x["carrier"] not in ("石虎快遞", "山羌物流", "水獺店到店", "企鵝冷鏈")], "只剩兩家的表").finish() == 1
