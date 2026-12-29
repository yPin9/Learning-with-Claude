"""接手後的第一條規則：訂之前有沒有問題、訂之後有沒有解決問題。"""
import sys
from collections import Counter
from datetime import datetime as D
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import REVIEW_DAY, T1, between, hours, rows
from ellab.stats import median, wilson

PERIODS = [("接手前半年", D(2025, 7, 1), T1), ("你接手四週", T1, REVIEW_DAY), ("規則之後", REVIEW_DAY, D(2026, 5, 8))]


def look(start, end):
    """那段期間送出的變更（看審查）與計畫部署、補救部署（看失敗）。"""
    prs = [p for p in between(rows("prs"), "opened", start, end) if p["team"] == "派車隊"]
    dep = [d for d in between(rows("deploys"), "deployed", start, end) if d["team"] == "派車隊"]
    if not prs or not dep:
        raise ValueError("這段期間沒有變更或部署")
    who = Counter(p["reviewer"] for p in prs)
    return dict(n=len(prs), wait=median(hours(p["opened"], p["first_review"]) for p in prs), fail=sum(d["failed"] for d in dep), dep=len(dep),
                chengen=who["P04"] / len(prs), weekly=who["P04"] / ((end - start).days / 7), zonghan=who["P05"] / len(prs))


if __name__ == "__main__":
    print("派車隊          部署失敗                    等首次審查   承恩審   宗翰審")
    for name, a, b in PERIODS:
        r = look(a, b)
        lo, hi = wilson(r["fail"], r["dep"])
        print(f"{name:<8}{r['fail']:>4}/{r['dep']:<3} = {r['fail'] / r['dep']:>3.0%}（{lo:.0%}～{hi:.0%}）{r['wait']:>9.1f} 小時{r['chengen']:>8.0%}{r['zonghan']:>8.0%}")
    before, after = (look(a, b)["weekly"] for _, a, b in PERIODS[1:])
    print(f"承恩每週要當第一個審查者：{before:.1f} → {after:.1f} 個")
    seen = [i for i in between(rows("incidents"), "start", T1, REVIEW_DAY) if i["team"] == "派車隊"]
    for i in seen:
        print(f"接手四週內的事故：{i['incident_id']}，{i['start']:%m-%d}，{i['trigger']}引起，{i['mitigated_min']} 分鐘緩解，{i['customers']} 家客戶")
