"""同一份紀錄，換一個定義，數字差多少。2026 年下半年。"""
import sys
from datetime import datetime as D, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import T2, between, hours, rows
from ellab.stats import median, pct

A, B = T2, D(2027, 1, 1)
WEEKS = (B - A).days / 7


def work_hours(a, b, start=9, end=18):
    """只算週一到週五 9～18 點。沒有扣國定假日。"""
    total, day = 0.0, a.replace(hour=0, minute=0)
    while day < b:
        if day.weekday() < 5:
            lo, hi = max(a, day + timedelta(hours=start)), min(b, day + timedelta(hours=end))
            total += max(0.0, (hi - lo).total_seconds() / 3600)
        day += timedelta(days=1)
    return total


if __name__ == "__main__":
    p = [x for x in between(rows("prs"), "deployed", A, B) if x["team"] == "派車隊"]
    print(f"[變更前置時間] 派車隊，{len(p)} 個變更")
    for name, f in (("第一次提交 → 上線", "first_commit"), ("送出審查 → 上線", "opened"), ("合併 → 上線", "merged")):
        v = [hours(x[f], x["deployed"]) for x in p]
        print(f"  {name:<12} 中位 {median(v):3.0f} 小時｜平均 {sum(v) / len(v):3.0f}｜最慢一成至少 {pct(v, 90):3.0f}｜只算上班時間的中位 {median(work_hours(x[f], x['deployed']) for x in p):3.0f}")
    d = [x for x in between(rows("deploys"), "deployed", A, B) if x["team"] == "司機隊"]
    real = [x for x in d if x["changes"]]
    days = {x["deployed"].date() for x in real}
    bad = sum(x["failed"] for x in d)
    print("[部署頻率與失敗率] 司機隊")
    print(f"  每一次都算            每週 {len(d) / WEEKS:4.1f} 次｜失敗 {bad}/{len(d)}＝{bad / len(d):.1%}")
    print(f"  不算沒有變更的部署    每週 {len(real) / WEEKS:4.1f} 次｜失敗 {bad}/{len(real)}＝{bad / len(real):.1%}")
    print(f"  有真的部署的日子      每週 {len(days) / WEEKS:4.1f} 天｜失敗的日子 {len({x['deployed'].date() for x in real if x['failed']})}/{len(days)}＝{len({x['deployed'].date() for x in real if x['failed']}) / len(days):.1%}")
