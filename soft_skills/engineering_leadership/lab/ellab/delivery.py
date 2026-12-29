"""交付資料：五個 DORA 指標、前置時間拆段、在製品、Little 定律。"""
from collections import Counter
from datetime import timedelta

from .data import between, hours, rows
from .stats import median

STAGES = [("寫", "first_commit", "opened"), ("等審查", "opened", "first_review"), ("審查到合併", "first_review", "merged"), ("等部署", "merged", "deployed")]


def stages(prs):
    """每一段的中位數（日曆小時）。中位數不能相加，所以總和對不上整段是正常的。"""
    out = {name: median(hours(p[a], p[b]) for p in prs) for name, a, b in STAGES}
    out["全程"] = median(hours(p["first_commit"], p["deployed"]) for p in prs)
    return out


def dora(team, start, end):
    """dora.dev 2026-01 版的五個指標。分母寫在旁邊，請一起讀。"""
    dep = [d for d in between(rows("deploys"), "deployed", start, end) if d["team"] == team]
    prs = [p for p in between(rows("prs"), "deployed", start, end) if p["team"] == team]
    if not dep or not prs:
        raise ValueError(f"{team} 在這段期間沒有部署或變更")
    failed = [d for d in dep if d["failed"]]
    weeks = (end - start).days / 7
    return dict(lead_time_h=median(hours(p["first_commit"], p["deployed"]) for p in prs), deploys_per_week=len(dep) / weeks,
                recovery_min=median(d["recovery_min"] for d in failed) if failed else None, fail_rate=len(failed) / len(dep),
                rework_rate=sum(d["kind"] == "rework" for d in dep) / len(dep), n_deploys=len(dep), n_changes=len(prs),
                empty_deploys=sum(d["changes"] == 0 for d in dep))


def wip(items, day):
    """某一天還沒做完的工作項目數。"""
    return sum(x["started"] <= day and (x["finished"] is None or x["finished"] > day) for x in items)


def flow(team, start, end):
    """平均在製品、每週完成數、平均週期時間，以及 Little 定律推出來的週期時間。"""
    items = [x for x in rows("work_items") if x["team"] == team]
    days = [start + timedelta(days=i) for i in range((end - start).days)]
    avg_wip = sum(wip(items, d) for d in days) / len(days)
    done = between(items, "finished", start, end)
    per_day = len(done) / len(days)
    cycle = sum((x["finished"] - x["started"]).days for x in done) / len(done)
    return dict(avg_wip=avg_wip, done_per_week=per_day * 7, cycle_days=cycle, little_days=avg_wip / per_day, interrupts=sum(x["type"] == "插單" for x in done) / len(done))


def reviewer_share(prs):
    c = Counter(p["reviewer"] for p in prs)
    return [(who, n / len(prs)) for who, n in c.most_common()]
