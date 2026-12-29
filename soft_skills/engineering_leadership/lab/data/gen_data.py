"""產生「渡口科技」的合成資料。固定種子；重跑會得到一模一樣的檔案。

用法（在 lab/ 執行）：uv run python data/gen_data.py [輸出目錄]
埋在資料裡的訊號寫在 answers/planted.md；tools/verify_data.py 會檢查它們還在。
"""
import csv
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent
OUT.mkdir(parents=True, exist_ok=True)
SEED = 20260105
D = datetime.fromisoformat
START, END = D("2025-07-01"), D("2026-12-31")
AI_DAY = D("2026-05-18")      # 全公司開通 AI 編碼工具
REVIEW_DAY = D("2026-02-02")  # 派車隊改成「核心模組都要承恩看過」
GOAL_DAY = D("2026-07-01")    # 司機隊的部署次數變成季目標


def rng(tag):
    """每張表用自己的亂數流，改一張不會連帶改掉別張。"""
    return np.random.default_rng([SEED, *tag.encode()])


def write(name, rows):
    with open(OUT / name, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def ts(d):
    return d.strftime("%Y-%m-%d %H:%M")


def workday(d):
    while d.weekday() >= 5:
        d += timedelta(days=1)
    return d


# ── 職級與薪資帶（月薪，虛構） ────────────────────────────────
LADDER = [
    ("E1", "工程師一級", "在指導下完成定義好的小工作", 55000),
    ("E2", "工程師二級", "獨立完成定義好的工作", 68000),
    ("E3", "工程師三級", "獨立把模糊的需求做成功能", 85000),
    ("E4", "資深工程師", "帶一個跨數週、多人參與的專案", 108000),
    ("E5", "主任工程師", "替一個團隊的技術方向負責", 140000),
    ("E6", "首席工程師", "處理橫跨數個團隊的技術問題", 180000),
    ("M1", "工程主管", "替一個團隊的人與交付負責", 135000),
    ("M2", "工程總監", "帶主管，替數個團隊負責", 175000),
    ("M3", "技術長", "替公司的技術投資與工程組織負責", 230000),
]
MID = {l: m for l, _, _, m in LADDER}

# (代號, 名字, 團隊, 角色, 職級, 到職, 離開, 離開原因, 工作方式, 2026 上半年長假天數, 薪資占中位數比例)
PEOPLE = [
    ("P01", "振宇", "管理", "CTO", "M3", "2019-03-04", "", "", "office", 0, 1.05),
    ("P02", "明哲", "管理", "工程總監", "M2", "2022-05-02", "2026-06-30", "自願", "office", 0, 1.00),
    ("P03", "你", "派車隊", "主管", "M1", "2021-09-01", "", "", "office", 0, 0.92),
    ("P04", "承恩", "派車隊", "後端", "E5", "2019-08-01", "2026-09-30", "自願", "office", 0, 0.86),
    ("P05", "宗翰", "派車隊", "後端", "E5", "2020-11-02", "", "", "hybrid", 0, 1.00),
    ("P06", "佳穎", "派車隊", "前端", "E3", "2023-06-01", "", "", "hybrid", 0, 1.04),
    ("P07", "俊傑", "派車隊", "後端", "E4", "2021-04-01", "", "", "office", 0, 0.99),
    ("P08", "書豪", "派車隊", "後端", "E3", "2022-10-03", "", "", "remote", 0, 0.97),
    ("P09", "怡安", "派車隊", "後端", "E2", "2025-01-06", "", "", "office", 0, 0.98),
    ("P10", "美玲", "派車隊", "測試", "E3", "2022-02-07", "", "", "hybrid", 0, 1.00),
    ("P11", "文傑", "司機隊", "主管", "M1", "2020-07-01", "", "", "office", 0, 1.02),
    ("P12", "", "司機隊", "行動", "E4", "2021-03-02", "", "", "office", 0, 1.01),
    ("P13", "", "司機隊", "行動", "E4", "2022-08-01", "", "", "remote", 0, 1.00),
    ("P14", "", "司機隊", "行動", "E3", "2023-02-06", "2026-11-13", "自願", "hybrid", 0, 0.90),
    ("P15", "", "司機隊", "後端", "E3", "2023-09-04", "", "", "office", 62, 0.99),
    ("P16", "", "司機隊", "行動", "E2", "2024-07-01", "", "", "office", 0, 1.03),
    ("P17", "", "司機隊", "測試", "E2", "2024-03-04", "", "", "hybrid", 0, 1.00),
    ("P18", "詩涵", "溫控隊", "主管", "M1", "2021-01-04", "", "", "hybrid", 0, 1.00),
    ("P19", "", "溫控隊", "韌體", "E4", "2021-06-01", "", "", "office", 0, 1.03),
    ("P20", "", "溫控隊", "後端", "E4", "2022-01-03", "", "", "hybrid", 0, 1.00),
    ("P21", "", "溫控隊", "後端", "E3", "2023-04-03", "", "", "remote", 0, 0.98),
    ("P22", "", "溫控隊", "資料", "E3", "2023-11-01", "", "", "office", 0, 1.02),
    ("P23", "", "溫控隊", "後端", "E2", "2024-09-02", "", "", "office", 0, 1.00),
    ("P24", "家豪", "帳務隊", "主管", "M1", "2020-02-03", "", "", "office", 0, 1.04),
    ("P25", "", "帳務隊", "後端", "E5", "2020-05-04", "", "", "office", 0, 0.98),
    ("P26", "", "帳務隊", "後端", "E4", "2021-11-01", "2026-08-14", "自願", "hybrid", 0, 0.93),
    ("P27", "", "帳務隊", "後端", "E3", "2022-12-01", "", "", "remote", 0, 0.99),
    ("P28", "", "帳務隊", "前端", "E3", "2023-08-01", "", "", "office", 74, 0.98),
    ("P29", "", "帳務隊", "測試", "E2", "2024-05-06", "", "", "office", 0, 1.01),
    ("P30", "志偉", "平台隊", "主管", "M1", "2020-09-01", "", "", "hybrid", 0, 1.03),
    ("P31", "", "平台隊", "平台", "E5", "2021-02-01", "", "", "hybrid", 0, 1.00),
    ("P32", "", "平台隊", "平台", "E4", "2022-06-01", "", "", "office", 0, 1.00),
    ("P33", "", "平台隊", "平台", "E3", "2023-03-01", "", "", "remote", 0, 0.97),
    ("P34", "", "平台隊", "平台", "E2", "2024-11-04", "", "", "office", 0, 1.02),
    # 2026 年到職
    ("P35", "", "司機隊", "行動", "E3", "2026-02-23", "", "", "office", 0, 1.05),
    ("P36", "", "溫控隊", "後端", "E3", "2026-03-16", "", "", "hybrid", 0, 1.06),
    ("P37", "", "平台隊", "平台", "E4", "2026-04-13", "", "", "remote", 0, 1.05),
    ("P38", "", "司機隊", "後端", "E3", "2026-08-03", "", "", "office", 0, 1.08),
    ("P39", "", "平台隊", "平台", "E3", "2026-09-01", "", "", "office", 0, 1.06),
    ("P40", "冠廷", "派車隊", "後端", "E4", "2026-11-02", "", "", "hybrid", 0, 1.09),
    ("P41", "", "帳務隊", "後端", "E3", "2026-11-16", "", "", "office", 0, 1.07),
    ("P42", "", "派車隊", "後端", "E3", "2026-12-01", "", "", "remote", 0, 1.08),
]
MANAGER = {"派車隊": "P03", "司機隊": "P11", "溫控隊": "P18", "帳務隊": "P24", "平台隊": "P30"}
TEAMS = list(MANAGER)


# 職務變動：人事表只記現況，歷史在這張表
MOVE_DAY = "2025-10-13"
CHANGES = [("P07", MOVE_DAY, "調動", "帳務隊", "派車隊"), ("P03", "2026-01-05", "接主管", "派車隊 E5", "派車隊 M1"), ("P03", "2026-07-01", "升任", "派車隊 M1", "工程總監 M2"),
           ("P05", "2026-07-01", "接主管", "派車隊 E5", "派車隊 M1"), ("P03", "2027-01-04", "升任", "工程總監 M2", "技術長 M3"), ("P01", "2027-01-04", "轉任", "技術長 M3", "顧問（每週一天）")]


def team_on(p, d):
    return "帳務隊" if p[0] == "P07" and d < D(MOVE_DAY) else p[2]


def active(d, team=None, ic=True):
    out = []
    for p in PEOPLE:
        if team and team_on(p, d) != team or ic and p[4][0] == "M":
            continue
        if D(p[5]) <= d and (not p[6] or d <= D(p[6])):
            out.append(p[0])
    return out


def gen_people():
    write("ladder.csv", [dict(level=l, title=t, scope=s, band_low=int(m * .85), band_mid=m, band_high=int(m * 1.15)) for l, t, s, m in LADDER])
    rows = []
    for pid, name, team, role, level, hired, left, why, mode, leave, ratio in PEOPLE:
        mgr = "" if pid == "P01" else "P01" if pid in ("P02", "P30") else MANAGER.get(team, "P01") if level[0] != "M" else "P02"
        rows.append(dict(person_id=pid, name=name or f"同事 {pid}", team=team, role=role, level=level, hired=hired, left=left, left_reason=why,
                         work_mode=mode, leave_days_2026h1=leave, monthly_salary=int(round(MID[level] * ratio, -2)), manager_id=mgr))
    write("people.csv", rows)
    write("role_changes.csv", [dict(person_id=a, effective=b, kind=c, before=x, after=y) for a, b, c, x, y in CHANGES])


# ── 變更與部署 ───────────────────────────────────────────────
def gen_delivery():
    r = rng("delivery")
    rate = {"派車隊": 13, "司機隊": 11, "溫控隊": 9, "帳務隊": 9, "平台隊": 8}
    deploy_gap = {"派車隊": 2, "司機隊": 5, "溫控隊": 3, "帳務隊": 4, "平台隊": 2}
    prs, deploys = [], []
    n = 0
    for team in TEAMS:
        pending = []
        d, next_deploy = START, START + timedelta(days=1)
        while d <= END:
            if d.weekday() < 5:
                ai_on = d >= AI_DAY
                lam = rate[team] / 5
                if ai_on:
                    lam *= 1.45 if team == "派車隊" else 1.2
                who = active(d, team)
                for _ in range(r.poisson(lam)):
                    n += 1
                    author = str(r.choice(who))
                    ai = float(np.clip(r.beta(2, 2.2), 0, 1)) if ai_on and r.random() < (.75 if team == "派車隊" else .5) else 0.0
                    typ = str(r.choice(["功能", "修錯", "技術債", "維運"], p=[.5, .25, .1, .15]))
                    lines = int(np.clip(r.lognormal(4.55 + (.75 * ai if ai else 0), .95), 3, 4000))
                    opened = d + timedelta(hours=float(r.uniform(9, 18)))
                    code_h = float(r.lognormal(np.log(19 if ai < .3 else 14), .7))
                    med = 7.5
                    if team == "派車隊" and d >= REVIEW_DAY:
                        med = 17 if not ai_on else 27
                    elif ai_on:
                        med = 9
                    wait = float(r.lognormal(np.log(med), .8)) * (1.25 if lines > 400 else 1)
                    if team == "派車隊":
                        p_ce = .24 if d < REVIEW_DAY else .62 if d <= D("2026-09-30") else 0
                        others = [x for x in who if x not in (author, "P04")]
                        reviewer = "P04" if "P04" in who and author != "P04" and r.random() < p_ce else str(r.choice(others))
                    else:
                        reviewer = str(r.choice([x for x in who if x != author]))
                    rev = opened + timedelta(hours=wait)
                    merged = rev + timedelta(hours=float(r.lognormal(np.log(5), .9)))
                    pending.append(dict(pr_id=f"C{n:05d}", team=team, author=author, first_commit=opened - timedelta(hours=code_h), opened=opened, first_review=rev,
                                        merged=merged, lines=lines, type=typ, ai_share=round(ai, 2), reviewer=reviewer))
            goal = team == "司機隊" and d >= GOAL_DAY
            if d >= next_deploy and d.weekday() < 5:
                at = d + timedelta(hours=float(r.uniform(14, 17)))
                ready = [p for p in pending if p["merged"] <= at]
                splits = [ready]
                if goal:  # 為了次數把一次部署拆開，再補幾次沒有變更的部署
                    k = min(len(ready), 2) or 0
                    splits = [ready[i::k] for i in range(k)] if k else []
                    splits += [[]] * int(r.integers(1, 3))
                for i, batch in enumerate(splits):
                    if not batch and not goal:
                        continue
                    did = f"D{len(deploys) + 1:05d}"
                    t = at + timedelta(minutes=25 * i)
                    big = sum(p["lines"] for p in batch)
                    p_fail = 0 if not batch else min(.5, .05 + .00006 * big + (.05 if team == "派車隊" and d >= AI_DAY else 0))
                    fail = r.random() < p_fail
                    rec = int(r.lognormal(np.log(55), .8)) if fail else ""
                    deploys.append(dict(deploy_id=did, team=team, deployed=ts(t), kind="planned", failed=int(fail), recovery_min=rec, changes=len(batch)))
                    for p in batch:
                        p["deployed"], p["deploy_id"] = t, did
                        prs.append(p)
                    if fail and r.random() < .7:
                        deploys.append(dict(deploy_id=f"D{len(deploys) + 1:05d}", team=team, deployed=ts(t + timedelta(minutes=int(rec))), kind="rework", failed=0, recovery_min="", changes=1))
                pending = [p for p in pending if p["merged"] > at]
                next_deploy = d + timedelta(days=1 if goal else deploy_gap[team])
            d += timedelta(days=1)
    prs.sort(key=lambda p: p["pr_id"])
    for p in prs:
        for k in ("first_commit", "opened", "first_review", "merged", "deployed"):
            p[k] = ts(p[k])
    cols = ["pr_id", "team", "author", "first_commit", "opened", "first_review", "merged", "deployed", "deploy_id", "lines", "type", "ai_share", "reviewer"]
    write("prs.csv", [{c: p[c] for c in cols} for p in prs])
    write("deploys.csv", sorted(deploys, key=lambda x: (x["deployed"], x["deploy_id"])))


# ── 工作項目 ─────────────────────────────────────────────────
def gen_items():
    r = rng("items")
    weekly = {"派車隊": 6.0, "司機隊": 5.2, "溫控隊": 4.6, "帳務隊": 4.4, "平台隊": 4.0}
    rows = []
    for team in TEAMS:
        d = START
        while d <= END - timedelta(days=7):
            busy = team == "派車隊" and d >= REVIEW_DAY
            for _ in range(r.poisson(weekly[team] * (1.1 if busy else 1))):
                p_int = {"派車隊": .33 if busy else .17, "平台隊": .35}.get(team, .15)
                interrupt = r.random() < p_int
                typ = "插單" if interrupt else str(r.choice(["功能", "修錯", "技術債"], p=[.62, .26, .12]))
                est = float(np.clip(r.lognormal(np.log(1.5 if interrupt else 4), .6), .5, 20))
                started = workday(d + timedelta(days=int(r.integers(0, 5))))
                created = started - timedelta(days=int(r.exponential(1 if interrupt else 18)))
                actual = est * float(r.lognormal(np.log(1.3), .45)) * (1.7 if busy and not interrupt else 1)
                blocked, waiting = 0.0, ""
                p_block = .42 if team == "帳務隊" else .14
                if not interrupt and r.random() < p_block:
                    blocked = float(np.clip(r.lognormal(np.log(4.5 if team == "帳務隊" else 2.5), .6), .5, 25))
                    others = [t for t in TEAMS if t != team]
                    waiting = "平台隊" if team == "帳務隊" and r.random() < .8 else str(r.choice(others))
                fin = workday(started + timedelta(days=float((actual + blocked) * 7 / 5)))
                rows.append(dict(item_id="", team=team, type=typ, planned=int(not interrupt), created=created.date().isoformat(), started=started.date().isoformat(),
                                 finished=fin.date().isoformat() if fin <= END else "", est_days=round(est, 1), blocked_days=round(blocked, 1), waiting_on=waiting))
            d += timedelta(days=7)
    rows.sort(key=lambda x: (x["started"], x["team"]))
    for i, x in enumerate(rows, 1):
        x["item_id"] = f"W{i:04d}"
    write("work_items.csv", rows)


# ── 績效評分 ─────────────────────────────────────────────────
DIMS = ["delivery", "craft", "collaboration", "impact"]
LENIENCY = {"P03": 0.0, "P11": 0.1, "P18": 0.65, "P24": -0.5, "P30": 0.05}


def gen_reviews():
    r = rng("reviews")
    rows, cal = [], []
    for period, day in (("2025H2", D("2025-12-31")), ("2026H1", D("2026-06-30"))):
        for p in PEOPLE:
            pid, _, team, _, level, hired, left, _, mode, leave, _ = p
            if level[0] == "M" or D(hired) > day - timedelta(days=90) or left and D(left) < day:
                continue
            true = float(np.clip(rng("true" + pid).normal(3.25, .45), 2.2, 4.4))
            fixed = {"P04": 4.2, "P05": 4.0, "P06": 3.5, "P08": 3.6}
            true = fixed.get(pid, true)
            mgr = MANAGER[team]
            if pid == "P07":
                true, mgr = (3.9, "P24") if period == "2025H2" else (2.3, "P03")
            bias = (-.35 if mode == "remote" else 0) + (-.4 if leave > 30 and period == "2026H1" else 0)
            team_peers = [x for x in active(day, team) if x != pid]
            peers = [str(x) for x in r.choice(team_peers, size=min(3, len(team_peers)), replace=False)]
            for role, rater, shift, noise in [("self", pid, .25, .3), ("manager", mgr, LENIENCY[mgr] + bias, .22)] + [("peer", q, float(rng("sev" + q).normal(0, .3)), .35) for q in peers]:
                halo = r.normal(0, noise)
                for dim in DIMS:
                    s = true + shift + halo + r.normal(0, .3)
                    rows.append(dict(period=period, person_id=pid, rater_role=role, rater_id=rater, dimension=dim, score=int(np.clip(round(s), 1, 5))))
            m = np.mean([x["score"] for x in rows if x["period"] == period and x["person_id"] == pid and x["rater_role"] == "manager"])
            cal.append(dict(period=period, person_id=pid, team=team if not (pid == "P07" and period == "2025H2") else "帳務隊", manager_id=mgr, proposed=int(np.clip(round(m), 1, 5)), final=""))
    for x in cal:
        x["final"] = x["proposed"]
        # 2026H1 的校準會議：遠端與請過長假的人容易被往下調，會議上沒有人提出證據
        pp = next(p for p in PEOPLE if p[0] == x["person_id"])
        if x["period"] == "2026H1" and (pp[8] == "remote" or pp[9] > 30) and x["proposed"] >= 3 and x["person_id"] != "P37":
            x["final"] = x["proposed"] - 1
    write("reviews.csv", rows)
    write("calibration.csv", cal)


# ── 問卷 ─────────────────────────────────────────────────────
QUESTIONS = ["我知道團隊這一季最重要的事是什麼", "我送出的變更一天內會有人看", "在團隊裡說出壞消息，不會因此吃虧", "照現在的工作量，我撐得下去",
             "主管的回饋幫我把工作做得更好", "我看得到自己在這裡的下一步", "工具和環境不會擋住我", "一年後我應該還會在這裡"]


def gen_survey():
    r = rng("survey")
    base = {"派車隊": [3.6, 3.7, 3.5, 3.4, 3.3, 3.2, 3.5, 3.8], "司機隊": [3.9, 3.8, 3.7, 3.6, 3.5, 3.4, 3.5, 3.7], "溫控隊": [4.0, 3.9, 4.0, 3.8, 3.9, 3.6, 3.6, 4.0],
            "帳務隊": [3.5, 3.6, 3.0, 3.3, 2.9, 2.9, 2.6, 3.2], "平台隊": [3.4, 3.7, 3.7, 3.0, 3.1, 3.2, 3.8, 3.5]}
    drift = {"派車隊": [0, -.45, -.05, -.35, .15, 0, 0, -.2], "司機隊": [.05, 0, -.2, -.05, 0, 0, 0, -.1]}
    rows, k = [], 0
    for qi, (q, day) in enumerate([("2025Q4", "2025-12-15"), ("2026Q1", "2026-03-16"), ("2026Q2", "2026-06-15"), ("2026Q3", "2026-09-14"), ("2026Q4", "2026-12-14")]):
        for team in TEAMS:
            for _ in active(D(day), team):
                if r.random() > .85:
                    continue
                k += 1
                mood = r.normal(0, .35)
                row = dict(response_id=f"S{k:03d}", quarter=q, team=team)
                for j in range(8):
                    mu = base[team][j] + drift.get(team, [0] * 8)[j] * qi + mood
                    row[f"q{j + 1}"] = int(np.clip(round(mu + r.normal(0, .55)), 1, 5))
                rows.append(row)
    write("survey.csv", rows)
    write("survey_questions.csv", [dict(question=f"q{i + 1}", text=t) for i, t in enumerate(QUESTIONS)])


# ── 招募：派車隊後端（2026-08-10 開缺） ───────────────────────
def gen_hiring():
    r = rng("hiring")
    rows, inter = [], []
    ability = {}
    for i in range(1, 85):
        cid = f"A{i:02d}"
        src = str(r.choice(["投遞", "推薦", "獵頭", "社群"], p=[.62, .12, .16, .10]))
        employed = int(r.random() < .68)
        a = float(r.normal(.35 if src == "推薦" else 0, 1))
        ability[cid] = a
        t = D("2026-08-10") + timedelta(days=int(r.integers(0, 21)))
        row = dict(cand_id=cid, source=src, employed=employed, applied=t.date().isoformat(), phone="", homework="", onsite="", offer="", outcome="", left_by="")
        def stop(outcome, by):
            row.update(outcome=outcome, left_by=by)
        while True:
            if r.random() > 1 / (1 + np.exp(-(a * .9 - .1))):
                stop("履歷未通過", "公司"); break
            t += timedelta(days=int(r.integers(4, 10))); row["phone"] = t.date().isoformat()
            if r.random() > 1 / (1 + np.exp(-(a * .8 + .8))):
                stop("電話未通過", "公司"); break
            t += timedelta(days=int(r.integers(3, 8))); row["homework"] = t.date().isoformat()
            if r.random() < (.52 if employed else .12):
                stop("作業題沒有交", "候選人"); break
            if r.random() > 1 / (1 + np.exp(-(a * 1.0 + .6))):
                stop("作業題未通過", "公司"); break
            t += timedelta(days=int(r.integers(8, 15))); row["onsite"] = t.date().isoformat()
            stop("面試", ""); break
        rows.append(row)
    fin = [x for x in rows if x["outcome"] == "面試"]
    panel = [("P03", 0, .55), ("P05", -.45, .5), ("P06", .25, .7), ("P20", .1, .6)]  # 評分鬆緊、雜訊
    qs = ["Q1 拆解需求", "Q2 除錯", "Q3 設計取捨", "Q4 合作經驗", "整體印象"]
    tot = {}
    for x in fin:
        talk = r.normal(0, 1)
        for rid, sev, noise in panel:
            for q in qs:
                mu = 3 + .7 * ability[x["cand_id"]] + sev if q != "整體印象" else 3 + .3 * ability[x["cand_id"]] + .75 * talk + sev
                s = int(np.clip(round(mu + r.normal(0, noise)), 1, 5))
                inter.append(dict(cand_id=x["cand_id"], interviewer=rid, question=q, score=s))
                if q != "整體印象":
                    tot[x["cand_id"]] = tot.get(x["cand_id"], 0) + s
    order = sorted(fin, key=lambda x: -tot[x["cand_id"]])
    for i, x in enumerate(order):
        if i < 4:
            days = 16 if x["employed"] else 9
            od = D(x["onsite"]) + timedelta(days=days)
            x["offer"] = od.date().isoformat()
            x["outcome"], x["left_by"] = [("婉拒錄取", "候選人"), ("錄取到職", ""), ("婉拒錄取", "候選人"), ("錄取到職", "")][i]
        else:
            x["outcome"], x["left_by"] = "面試未通過", "公司"
    write("candidates.csv", rows)
    write("interviews.csv", inter)


# ── 事故 ─────────────────────────────────────────────────────
def gen_incidents():
    r = rng("incidents")
    rows = []
    days = sorted(int(x) for x in r.choice((END - START).days - 5, size=27, replace=False))
    for i, dd in enumerate(days, 1):
        t = START + timedelta(days=dd, minutes=int(r.integers(5 * 60, 22 * 60)))
        team = str(r.choice(TEAMS, p=[.34, .18, .16, .16, .16]))
        sev = int(r.choice([1, 2, 3], p=[.15, .35, .5]))
        fixer = int(r.random() < .55)
        exec_in = int(sev == 1 or r.random() < .15)
        detect = int(r.lognormal(np.log(14), .7))
        fix = int(r.lognormal(np.log({1: 95, 2: 62, 3: 38}[sev]), .5) * (1.45 if fixer else 1))
        rows.append(dict(start=t, team=team, severity=sev, detected_min=detect, mitigated_min=detect + fix, commander_is_fixer=fixer, exec_in_channel=exec_in,
                         customers=int(np.clip(r.lognormal(np.log({1: 40, 2: 14, 3: 4}[sev]), .5), 1, 172)), trigger=str(r.choice(["部署", "設定變更", "第三方服務", "資料量成長", "不明"], p=[.4, .2, .15, .15, .1]))))
    rows = [x for x in rows if x["start"].date().isoformat() != "2026-04-16"]
    rows.append(dict(start=D("2026-04-16 05:20"), team="派車隊", severity=1, detected_min=41, mitigated_min=252, commander_is_fixer=1, exec_in_channel=1, customers=38, trigger="部署"))
    rows.sort(key=lambda x: x["start"])
    out = []
    for i, x in enumerate(rows, 1):
        x["start"] = ts(x["start"])
        out.append(dict(incident_id=f"INC-{i:02d}", **x))
    write("incidents.csv", out)


# ── 承諾、決定與預測 ─────────────────────────────────────────
def gen_commitments():
    r = rng("commit")
    who = [("柏翰", "業務"), ("品妤", "產品"), ("你", "工程")]
    rows = []
    for i in range(1, 25):
        name, dept = who[[0, 0, 1, 2][i % 4]]
        made = D("2025-09-01") + timedelta(days=int(i * 17 + r.integers(0, 9)))
        p50 = int(np.clip(r.lognormal(np.log(24), .45), 6, 70))
        p90 = int(p50 * float(r.uniform(1.25, 1.6)))
        promised = int(p50 * {"業務": r.uniform(.6, .9), "產品": r.uniform(.85, 1.15), "工程": r.uniform(1.1, 1.5)}[dept])
        actual = int(max(4, p50 * r.lognormal(np.log(1.28), .38)))
        rows.append(dict(commit_id=f"K{i:02d}", made=made.date().isoformat(), promised_by=name, dept=dept, asked_engineers_first=int(dept == "工程" or r.random() < (.25 if dept == "業務" else .7)),
                         eng_p50_days=p50, eng_p90_days=p90, promised_days=promised, actual_days=actual))
    write("commitments.csv", rows)


def gen_forecasts():
    r = rng("forecast")
    topics = ["會在承諾日前交付", "錄取的人會接受", "改了之後等待審查會縮短", "這個人半年內不會離開", "事故不會在一季內重複發生", "別的團隊會準時交出介面"]
    rows = []
    for i in range(1, 41):
        p = float(r.choice([.6, .7, .8, .9, .95], p=[.15, .2, .3, .25, .1]))
        true = .5 + (p - .5) * .45  # 過度自信：說九成，實際約七成
        made = D("2025-11-03") + timedelta(days=int(i * 7 + r.integers(0, 5)))
        rows.append(dict(forecast_id=f"F{i:02d}", made=made.date().isoformat(), claim=topics[i % 6], probability=p, resolve_by=(made + timedelta(days=60)).date().isoformat(), happened=int(r.random() < true)))
    write("forecasts.csv", rows)


# ── 你的行事曆（三個時點各一週） ──────────────────────────────
def gen_calendar():
    r = rng("calendar")
    plan = {
        "2026-01-12": dict(寫程式=17, 審查與救火=11, 一對一=1, 團隊會議=5, 跨團隊=2, 招募=0, 規劃與寫作=1, 行政=3),
        "2026-05-11": dict(寫程式=7, 審查與救火=14, 一對一=4, 團隊會議=6, 跨團隊=7, 招募=0, 規劃與寫作=2, 行政=4),
        "2026-10-12": dict(寫程式=0, 審查與救火=6, 一對一=7, 團隊會議=6, 跨團隊=14, 招募=7, 規劃與寫作=3, 行政=5),
    }
    chunk = dict(寫程式=1.5, 審查與救火=.5, 一對一=.5, 團隊會議=1, 跨團隊=1, 招募=1, 規劃與寫作=1, 行政=.5)
    planned = dict(寫程式=.6, 審查與救火=.1, 一對一=.9, 團隊會議=1, 跨團隊=.7, 招募=1, 規劃與寫作=.5, 行政=.5)
    rows = []
    for week, hours in plan.items():
        blocks = []
        for cat, h in hours.items():
            while h > 1e-9:
                c = min(chunk[cat] if r.random() < .6 else .5, h)
                blocks.append((cat, c)); h -= c
        r.shuffle(blocks)
        load = [0.0] * 5
        per_day = [[] for _ in range(5)]
        for cat, c in blocks:  # 每一塊放進目前最空的那一天
            k = load.index(min(load)); load[k] += float(c); per_day[k].append((str(cat), float(c)))
        for k, day_blocks in enumerate(per_day):
            clock = 9.0
            for cat, c in day_blocks:
                if clock < 13 and clock + c > 12:
                    clock = max(clock, 13.0)
                s = D(week) + timedelta(days=k, hours=clock)
                rows.append(dict(week=week, start=ts(s), end=ts(s + timedelta(hours=c)), category=cat, planned=int(r.random() < planned[cat])))
                clock += c
    write("calendar.csv", rows)


def gen_finance():
    json.dump({
        "note": "虛構公司。金額單位：新臺幣元。",
        "as_of": "2026-12-31", "customers": 172, "avg_annual_contract": 800000, "arr": 137600000,
        "arr_growth_yoy": {"2024": 0.46, "2025": 0.31, "2026": 0.12}, "largest_customer_share_before_loss": 0.07,
        "cash": 48000000,
        "headcount": {"engineering": 38, "product_design": 8, "sales_marketing": 24, "support_onboarding": 22, "g_and_a": 16},
        "avg_monthly_salary_non_engineering": 62000, "months_per_year_paid": 14, "employer_loading": 0.18,
        "annual_other_costs": {"cloud": 12500000, "tools_and_ai": 5200000, "office": 9000000, "marketing": 11000000, "professional_services": 3300000},
        "board_ask": {"date": "2026-12-18", "min_runway_months": 24, "deadline": "2027-03-31"},
    }, open(OUT / "finance.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    for f in (gen_people, gen_delivery, gen_items, gen_reviews, gen_survey, gen_hiring, gen_incidents, gen_commitments, gen_forecasts, gen_calendar, gen_finance):
        f()
    print(f"寫入 {OUT}：", ", ".join(f"{p.name}({sum(1 for _ in open(p, encoding='utf-8')) - 1})" for p in sorted(OUT.glob("*.csv"))))
