"""Final 的評分器。用法：uv run python final/evaluate.py <資料夾>...（預設 final/mine）

資料夾裡要有 plan.json 與 board.md。通過回 0，有問題回 1，讀不到檔案回 2。
模擬、重放、試算只要有一項沒有真的跑到，就算沒通過。
"""
import importlib.util
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
LAB = HERE.parent
sys.path[:0] = [str(LAB), str(HERE)]
import crowd                                                          # noqa: E402
from ch07.chain import ceiling                                        # noqa: E402
from ch32.expiry import start as last_start                           # noqa: E402
from ch43.prr import ITEMS as PRR                                     # noqa: E402
from srelab.data import deps, rows                                    # noqa: E402
import csv                                                            # noqa: E402


def module(name, path):
    """練習的資料夾名稱有連字號，不能直接 import。"""
    spec = importlib.util.spec_from_file_location(name, LAB / path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


PA, PB = module("practice_a", "practice-a/check.py"), module("practice_b", "practice-b/score.py")
GOAL = json.loads((HERE / "goal.json").read_text(encoding="utf-8"))
with open(HERE / "items.csv", encoding="utf-8", newline="") as f:
    ITEMS = {r["id"]: {**r, "days": float(r["days"]), "month": float(r["month"]), "saves": float(r["saves"]),
                       **{k: r[k].split() for k in ("needs", "closes", "unlocks")}} for r in csv.DictReader(f)}
D = date.fromisoformat
FROM, TO, YEAR_END = D(GOAL["from"]), D(GOAL["to"]), D(GOAL["year_end"])
SEASON, GATE_NIGHT = D(GOAL["season_onsale"]), D(GOAL["season_gate"])
ONSALES = [D(x) for x in GOAL["onsales"]]
WEEKS = [FROM + timedelta(days=7 * i) for i in range(13)]
OWNED = {r["id"]: r for r in rows("expiry")}
A_TIER = [r["dataset"] for r in rows("backups") if r["tier"] == "A"]
OPEN = [a for a in rows("actions") if not a["closed"]]
EXTRA_MACHINE = 1.5                                                  # 一台一個月 1.5 萬（Ch 27）
STEPS = {"load": "壓測", "runbook": "手冊由沒寫的人照做", "rollback": "真的退一次版", "fallback": "把依賴真的關掉",
         "timeouts": "逾時、重試、隊伍上限重量一次", "oncall": "值班的人演練"}
EXITS = {("browse", "ai"): ["W40"], ("browse", "browse"): ["W41"], ("browse", "cloud-zone"): ["W41"],
         ("checkout", "fuan"): ["W34", "W33"], ("gate", "gate"): ["W39"], ("gate", "tickets-db"): ["W39"], ("gate", "cloud-zone"): ["W39"]}
VAGUE = {"", "?", "？", "todo", "待定", "之後補", "無", "加強", "持續改善", "提升穩定度", "大家", "全體", "相關同仁"}
empty = lambda v, n=1: not isinstance(v, str) or v.strip().lower() in VAGUE or len(v.strip()) < n
number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and v == v


def day(v):
    try:
        return D(v)
    except (TypeError, ValueError):
        return None


def workdays(a, b):
    return sum((a + timedelta(days=i)).weekday() < 5 for i in range((b - a).days + 1))


def doing(p):
    """現在就做的：{編號: (開始, 結束, 負責人)}"""
    return {k: (D(v["start"]), D(v["end"]), v["owner"]) for k, v in p["work"].items() if v["do"] == "now"}


def weekly(now, group=None):
    """人日平均攤在工作天上，每週各要多少。"""
    out = []
    for w in WEEKS:
        out.append(sum(ITEMS[k]["days"] * workdays(max(a, w), min(b, w + timedelta(days=6))) / workdays(a, b)
                       for k, (a, b, _) in now.items() if (group is None or ITEMS[k]["group"] == group) and max(a, w) <= min(b, w + timedelta(days=6))))
    return out


def totals(p):
    now, s = doing(p), {**crowd.NOW, **p["overload"]["change"]}
    left = lambda b: (YEAR_END - b).days / 30.4
    cash = sum(ITEMS[k]["month"] * left(b) for k, (_, b, _) in now.items())
    more = max(0, s["seat_machines"] - crowd.NOW["seat_machines"])
    if more and "W10" not in now and "W08" in now:                  # 沒有自動調整，多的機器只能一直開著
        cash += more * EXTRA_MACHINE * left(now["W08"][1])
    return {"days": sum(ITEMS[k]["days"] for k in now), "cash": cash, "saves": sum(ITEMS[k]["saves"] for k in now),
            "closed": [a["id"] for a in OPEN if all(k in now for k in ITEMS if a["id"] in ITEMS[k]["closes"])]}


@cache
def truth():
    from srelab import traffic as T
    t, b = (sum(x) for x in T.load("checkout"))
    g = T.minute("2027-02-19 12:00")
    t1, b1 = (sum(x[g:g + 60]) for x in T.load("checkout"))
    return {"onsale_0219": (1 - b1 / t1) * 100, "february": (1 - b / t) * 100, "actions_open": len(OPEN),
            "actions_overdue": sum(a["due"] < GOAL["from"] for a in OPEN),
            "a_tier_never_restored": sum(r["tier"] == "A" and not r["last_restore_test"] for r in rows("backups")),
            "expiring_in_90_days": sum(FROM <= D(r["expires"]) <= D("2027-05-31") for r in rows("expiry"))}


# ---------- 格式：沒填完就不往下算 ----------
def check_form(p):
    out = []
    want = {"now": dict, "slo": str, "risks": list, "work": dict, "cut_first": list, "overload": dict, "alerts": dict,
            "expiry": dict, "restore": dict, "org": dict, "season": dict, "milestones": list}
    out += [f"{k} 沒有填" for k, t in want.items() if not isinstance(p.get(k), t) or not p[k]]
    if not isinstance(p.get("work"), dict) or not isinstance(p.get("overload"), dict):
        return out
    out += [f"{k}（{r['name']}）沒有決定：漏掉不等於不做" for k, r in ITEMS.items() if k not in p["work"]]
    out += [f"沒有 {k} 這個項目" for k in p["work"] if k not in ITEMS]
    for k, v in p["work"].items():
        if not isinstance(v, dict) or v.get("do") not in ("now", "later", "no"):
            out.append(f"{k} 的 do 要是 now、later 或 no")
        elif v["do"] == "now":
            a, b = day(v.get("start")), day(v.get("end"))
            if not a or not b or not FROM <= a <= b <= TO or not workdays(a, b):
                out.append(f"{k} 的日期要在 {FROM} 到 {TO} 之間，開始不能晚於結束")
            if empty(v.get("owner")):
                out.append(f"{k} 沒有負責人")
            if empty(v.get("done"), 6):
                out.append(f"{k} 沒有寫怎樣算做完")
        elif empty(v.get("why"), 8):
            out.append(f"{k} 不做，沒有寫理由")
        elif v["do"] == "later" and not (day(v.get("revisit")) and day(v["revisit"]) > TO):
            out.append(f"{k} 說之後再談，沒有寫 {TO} 之後的哪一天談")
        elif v["do"] == "no" and empty(v.get("flip"), 8):
            out.append(f"{k} 說不做，沒有寫什麼情況會改變主意")
    c = p["overload"].get("change")
    if not isinstance(c, dict) or not c:
        out.append("overload.change 是空的：一項都沒有改，就是二月那一天")
    else:
        out += [f"沒有「{k}」這個設定；可以改的寫在 now.json" for k in c if k not in crowd.NOW]
        for k, lo, hi in (("edge_timeout", .1, 60), ("order_timeout", .1, 60), ("pay_timeout", .1, 60), ("edge_tries", 1, 10), ("order_tries", 1, 10),
                          ("retry_budget", .01, 1), ("seat_queue", 0, 1e5), ("seat_machines", 1, 24), ("zones", 2, 3), ("pay_slots", 1, 200)):
            if k in c and (not number(c[k]) or not lo <= c[k] <= hi or (k not in ("edge_timeout", "order_timeout", "pay_timeout", "retry_budget") and c[k] != int(c[k]))):
                out.append(f"{k} 要在 {lo:g} 到 {hi:g} 之間" + ("" if "timeout" in k or "budget" in k else "，而且是整數"))
        if "report_off" in c and not isinstance(c["report_off"], bool):
            out.append("report_off 要填 true 或 false")
        if "shed" in c and (not isinstance(c["shed"], dict) or set(c["shed"]) != {"pay", "order", "map", "report"} or not all(number(x) and 0 <= x <= 1e5 for x in c["shed"].values())):
            out.append("shed 要有 pay、order、map、report 四個數字")
    return out


# ---------- 各類檢查。每一個都回傳問題清單 ----------
def check_now(p, notes):
    t = truth()
    return [f"now.{k}：資料算出來是 {v:.4g}，你寫 {p['now'].get(k)}" for k, v in t.items()
            if not number(p["now"].get(k)) or abs(p["now"][k] - v) > 0.06]


def check_people(p, notes):
    out, now, t = [], doing(p), totals(p)
    pool = GOAL["people"] * GOAL["share"] * 65
    cap = pool - GOAL["reserve"]
    if t["days"] > cap:
        out.append(f"共 {t['days']:.0f} 人日，能用的是 {cap:.0f}（可調 {pool:.0f}，留 {GOAL['reserve']} 給新冒出來的行動項）")
    week = GOAL["people"] * GOAL["share"] * 5
    for name, limit in {None: week, **GOAL["groups"]}.items():
        load = weekly(now, name)
        i = max(range(13), key=load.__getitem__)
        if load[i] > limit + 0.05:
            out.append(f"{name or '全部'}：{WEEKS[i]:%m/%d} 那週要 {load[i]:.1f} 人日，一週最多 {limit:g}")
    by = {}
    for k, (a, b, who) in now.items():
        by.setdefault(who, []).append((a, b, k))
    for who, xs in by.items():
        for a, _, _ in xs:
            same = [k for x, y, k in xs if x <= a <= y]
            if len(same) > 2:
                out.append(f"{who}在 {a:%m/%d} 同時負責 {len(same)} 項（{'、'.join(same)}），上限 2（Ch 19）")
                break
        share = sum(ITEMS[k]["days"] for *_, k in xs) / t["days"]
        if share > 0.35:
            out.append(f"{who}一個人負責 {share:.0%} 的工作量，請假兩週整份計畫就停了")
    cut = p["cut_first"]
    bad = [k for k in cut if k not in now or k in GOAL["must"]]
    if bad:
        out.append(f"cut_first 裡的 {'、'.join(map(str, bad))} 不能砍，或本來就沒有要做")
    elif len(set(cut)) != len(cut) or sum(ITEMS[k]["days"] for k in cut) < 0.15 * t["days"]:
        out.append("cut_first 加起來不到總量的一成五：進度落後的時候，等於沒有想好先砍什麼")
    notes.append(f"人力：{t['days']:.0f}／{cap:.0f} 人日；最滿的一週 {max(weekly(now)):.1f}／{week:g}；平台最滿 {max(weekly(now, '平台')):.1f}／10")
    return out


def check_cash(p, notes):
    t = totals(p)
    notes.append(f"現金：到年底新增 {t['cash']:.0f} 萬，上限 {GOAL['cash']}；省下的每月 {t['saves']:.1f} 萬不能抵")
    return [f"到年底要新增 {t['cash']:.0f} 萬現金，上限 {GOAL['cash']} 萬"] if t["cash"] > GOAL["cash"] else []


def check_order(p, notes):
    out, now, c = [], doing(p), p["overload"]["change"]
    out += [f"{k}（{ITEMS[k]['name']}）一定要排：{why}" for k, why in GOAL["must"].items() if k not in now]
    for k, (a, b, _) in now.items():
        for n in ITEMS[k]["needs"]:
            if n not in now:
                out.append(f"{k} 要先有 {n}，計畫裡沒有")
            elif now[n][1] >= a:
                out.append(f"{k} 要等 {n} 做完（{now[n][1]:%m/%d}）才能開始")
    if "W01" in now and now["W01"][1] >= ONSALES[0]:
        out.append(f"第一場大型開賣是 {ONSALES[0]:%m/%d}，W01 要在那之前做完")
    guard = [k for k in ("W02", "W03", "W04", "W11", "W13") if k in now and now[k][1] < ONSALES[0]]
    if not guard:
        out.append(f"{ONSALES[0]:%m/%d} 開賣之前沒有任何止血：保護（W02、W03、W04、W11）或手冊（W13）至少要有一項")
    live = [k for k in now if ITEMS[k]["unlocks"]]
    for k in live:
        if (hit := next((o for o in ONSALES if o - timedelta(days=1) <= now[k][1] <= o), None)):
            out.append(f"{k} 在 {now[k][1]:%m/%d} 上線，撞到 {hit:%m/%d} 的開賣凍結")
    for d in sorted({now[k][1] for k in live}):
        same = [k for k in live if now[k][1] == d]
        if len(same) > 1:
            out.append(f"{'、'.join(same)} 同一天上線（{d:%m/%d}），出事時分不出是哪一項")
    if "W07" in now and live and (late := [k for k in live if now[k][1] >= now["W07"][1]]):
        out.append(f"壓測 {now['W07'][1]:%m/%d} 就結束，{'、'.join(late)} 還沒上線：沒有測到要用的那一組設定")
    for key in c:
        owner = next(k for k in ITEMS if key in ITEMS[k]["unlocks"])
        if owner not in now:
            out.append(f"overload 改了 {key}，但 {owner}（{ITEMS[owner]['name']}）沒有要做")
    return out


@cache
def pool():
    return ProcessPoolExecutor(5)


@cache
def simulate(text, seeds):
    """一組設定跑四種情境、每種三個種子。text 是排好序的 JSON，相同的設定不重跑。"""
    jobs = [(text, s, x) for s in GOAL["scenes"] for x in seeds]
    got = list(pool().map(crowd.one, jobs))
    out = {}
    for (_, s, _), r in zip(jobs, got):
        out.setdefault(s, []).append(r)
    return out


def check_overload(p, notes):
    out, o = [], p["overload"]
    slo = json.loads((LAB / p["slo"]).read_text(encoding="utf-8"))
    runs = simulate(json.dumps({**crowd.NOW, **o["change"]}, sort_keys=True), crowd.SEEDS)
    if set(runs) != set(GOAL["scenes"]) or any(len(r) != len(crowd.SEEDS) for r in runs.values()):
        return ["模擬沒有跑完，不算通過"]
    say = {"bought": "來的人買到", "picked": "來的人選到座位", "finish": "選到座位的人買到"}
    for scene, need in GOAL["scenes"].items():
        r = runs[scene]
        worst = {k: min(x[k] for x in r) for k in say}
        for k, v in need.items():
            if k == "back":
                if not all(x["back"] for x in r):
                    out.append(f"兩倍人潮＋{scene}：故障結束後的一分鐘內沒有恢復（{sum(not x['back'] for x in r)}／{len(r)} 次）")
            elif worst[k] < v:
                out.append(f"兩倍人潮＋{scene}：{say[k]} {worst[k]:.0%}，至少要 {v:.0%}")
        notes.append(f"兩倍人潮，{scene}：選到座位 {worst['picked']:.0%}，買到 {worst['bought']:.0%}，座位圖 {min(x['map'] for x in r):.0%}")
    step, goal = min(x["step"] for x in runs["沒有故障"]), slo["onsale"]["target"]
    if step < goal and empty(o.get("below_target"), 20):
        out.append(f"沒有故障時每一步成功 {step:.1%}，低於你自己的開賣目標 {goal:.0%}：加容量、改目標，或在 below_target 寫明誰接受")
    if empty(o.get("signed_by")):
        out.append("overload.signed_by 是空的：撐不住時要放棄誰，得有人同意")
    if "shed" in o["change"] and (not isinstance(o.get("sees"), dict) or any(empty(o["sees"].get(k), 8) for k in ("pay", "order", "map", "report"))):
        out.append("overload.sees 沒有寫四級被放棄時，畫面上各看到什麼")
    left = o.get("not_covered")
    if not isinstance(left, list) or sum(not empty(x, 10) for x in left) < 2:
        out.append("overload.not_covered 至少寫兩件模擬沒有考到的事")
    return out


@cache
def replay(text):
    d, notes = json.loads(text), []
    if bad := PB.check_form(d):
        return [f"規則表：{x}" for x in bad[:3]], []
    found = PB.check_replay(d, notes) + PB.check_exams(d, notes) + PB.check_luck(d, notes)
    return [x for x in found if not x.startswith("　")], notes


def check_alerts(p, notes):
    a, now = p["alerts"], doing(p)
    text = (LAB / a["rules"]).read_text(encoding="utf-8")
    out, got = replay(text)
    if not out and len(got) < 5:
        return ["告警沒有真的重放，不算通過"]
    out = [f"二月重放：{x}" for x in out]
    notes += [x for x in got if x.startswith(("二月叫人", "多久有人"))]
    begin, off = day(a.get("parallel_from")), day(a.get("old_off"))
    if "W14" not in now:
        out.append("沒有排 W14：規則寫好了，沒有人把它上線")
    elif not begin or not off or (off - begin).days < 14 or not now["W14"][0] <= begin or off > TO:
        out.append("新舊規則要並行至少 14 天，舊的才能降級；日期要落在 W14 開始之後、計畫結束之前")
    if any(r.get("kind") == "release" for r in json.loads(text).get("rules", [])) and "W15" not in now:
        out.append("規則裡有上版後檢查，但 W15（版本標籤）沒有要做：正式環境裡這條不會響")
    if empty(a.get("signed_by")):
        out.append("alerts.signed_by 是空的：刪舊規則要有人簽名")
    return out


@cache
def slo_file(text):
    d = json.loads(text)
    return PA.check_form(d)[:3] or PA.check_policy(d) + PA.check_replay(d, []), bool(PA.check_form(d))


def check_slo(p, notes):
    text = (LAB / p["slo"]).read_text(encoding="utf-8")
    d, now, (bad, unread) = json.loads(text), doing(p), slo_file(text)
    out = [f"SLO 檔案：{x}" for x in bad]
    if unread:
        return out
    graph = deps()
    for j in d["journeys"]:
        real, lost = {}, []
        for s in j["softened"]:
            need = EXITS.get((j["id"], s["dependency"]), [])
            if any(k in now for k in need):
                real[s["dependency"]] = s["works"]
            else:
                lost.append(f"{s['dependency']}（{'或'.join(need)}）")
        top = ceiling(graph, j["id"], real)[0]
        if j["target"] > top:
            out.append(f"{j['name']}目標 {j['target']:.1%}，照這份計畫只撐得起 {top:.2%}；沒有要做的退路：{'、'.join(lost) or '沒有寫'}")
        else:
            notes.append(f"{j['name']} {j['target']:.1%}：照計畫撐得起 {top:.2%}" + (f"，沒算進退路 {'、'.join(lost)}" if lost else ""))
    return out


def check_expiry(p, notes):
    out = []
    for k, r in OWNED.items():
        e = p["expiry"].get(k)
        if not isinstance(e, dict):
            out.append(f"{k} {r['name']}：{r['expires']} 到期，計畫裡沒有")
            continue
        limit, d = last_start(r), day(e.get("start"))
        if k == "E-06":
            limit = SEASON - timedelta(days=30)                      # 十一月賣出的票就要用新的那一把簽
        if empty(e.get("owner")) or "離職" in e["owner"]:
            out.append(f"{k} {r['name']}：沒有負責人")
        elif empty(e.get("backup")) or e["backup"] == e["owner"]:
            out.append(f"{k} {r['name']}：沒有第二個人")
        if not d or not FROM <= d <= limit:
            out.append(f"{k} {r['name']}：最晚 {limit} 要動手，你寫 {e.get('start')}")
        if empty(e.get("proof"), 6):
            out.append(f"{k} {r['name']}：沒有寫看到什麼才算換好")
    return out


def check_restore(p, notes):
    out, now = [], doing(p)
    for name in A_TIER:
        r = p["restore"].get(name)
        d = day(r.get("date")) if isinstance(r, dict) else None
        if not d or not FROM <= d <= TO:
            out.append(f"{name} 是 A 級，九十天內沒有排還原演練")
            continue
        if d in ONSALES:
            out.append(f"{name} 的演練排在 {d:%m/%d}，那天有大型開賣")
        if empty(r.get("by")) or empty(r.get("verify"), 8):
            out.append(f"{name}：沒有寫誰做，或怎麼驗證還原出來的是對的")
    who = {p["restore"].get(n, {}).get("by") for n in ("orders-db", "seats-db")}
    if who == {"立安"}:
        out.append("兩個最重要的資料庫都由立安還原：演練過的還是同一個人")
    if "W23" in now:
        d = day(p["restore"].get("offsite"))
        if not d or not now["W23"][1] <= d <= TO:
            out.append("W23 做完之後，沒有從新的那一份還原過（restore.offsite 填日期）")
    elif empty(p["restore"].get("same_account_accepted_by"), 2):
        out.append("備份還在同一個帳號，沒有人簽名接受（restore.same_account_accepted_by）")
    return out


def check_org(p, notes):
    o, out = p["org"], []
    if empty(o.get("lead")) or not number(o.get("share")) or not 0.2 <= o["share"] <= 1:
        out.append("org 要有一位負責人（lead）與每週撥幾成時間（share，0.2 到 1）")
    if not isinstance(o.get("dropped"), list) or not o["dropped"] or any(empty(x, 6) for x in o["dropped"]):
        out.append("org.dropped 是空的：給了頭銜，沒有拿掉舊工作")
    if empty(o.get("backup")) or o.get("backup") == o.get("lead"):
        out.append("org.backup：負責人請假時誰接")
    stop = o.get("stop")
    if not isinstance(stop, dict) or any(empty(stop.get(k), n) for k, n in (("who", 2), ("rule", 6), ("overrule", 2))):
        out.append("org.stop 要寫誰能喊停、照哪一條、誰能推翻")
    c = o.get("on_call")
    if not isinstance(c, dict) or not isinstance(c.get("people"), list) or len({x for x in c["people"] if not empty(x)}) < 4:
        out.append("org.on_call.people 至少四位不同的人")
    elif "W30" in doing(p) and len(set(c["people"])) < 8:
        out.append("排了 W30（再補四人），值班名單還是不到八位")
    if isinstance(c, dict) and (empty(c.get("handoff")) or not day(c.get("legal_check")) or not FROM <= day(c["legal_check"]) <= TO):
        out.append("org.on_call 要寫交接時間，以及哪一天問過人資與法務（legal_check）")
    return out


def check_season(p, notes):
    out, s = [], p["season"]
    for k, what in STEPS.items():
        d, days = day(s.get(k)), PRR[k][2]
        if not d or not TO < d < SEASON:
            out.append(f"season.{k}：六月到 {SEASON:%m/%d} 之間沒有排「{what}」")
        elif (SEASON - d).days > days:
            out.append(f"season.{k}：{d:%m/%d} 的「{what}」到 {SEASON:%m/%d} 已經 {(SEASON - d).days} 天，Ch 43 只認 {days} 天內的證據")
    d = day(s.get("gate_drill"))
    if not d or not SEASON < d < GATE_NIGHT:
        out.append(f"season.gate_drill：{SEASON:%m/%d} 到 {GATE_NIGHT:%m/%d} 之間沒有排入場演練")
    return out


def check_story(p, notes):
    out, now = [], doing(p)
    known = {r["id"] for r in rows("incidents")} | {r["id"] for r in rows("actions")} | set(OWNED) | {r["dataset"] for r in rows("backups")}
    if len(p["risks"]) != 3:
        out.append(f"risks 要剛好三個，現在 {len(p['risks'])} 個")
    for i, r in enumerate(p["risks"], 1):
        if not isinstance(r, dict) or empty(r.get("name"), 6) or empty(r.get("left"), 10):
            out.append(f"第 {i} 個風險：沒有名稱，或沒有寫做完之後還剩什麼")
            continue
        if not isinstance(r.get("evidence"), list) or not set(map(str, r["evidence"])) & known:
            out.append(f"第 {i} 個風險：evidence 要有事故、行動項、到期項目或備份的編號")
        idle = [k for k in r.get("work") or ["（空的）"] if k not in now]
        if idle:
            out.append(f"第 {i} 個風險靠 {'、'.join(map(str, idle))}，但計畫裡沒有要做")
    ms = p["milestones"]
    dates = [day(m.get("date")) if isinstance(m, dict) else None for m in ms]
    if len(ms) < 3 or None in dates or dates != sorted(set(dates)) or any(not FROM < d <= TO for d in dates):
        out.append("milestones 至少三個，日期由早到晚，都在九十天內")
    elif max((b - a).days for a, b in zip([FROM] + dates, dates)) > 35 or (TO - dates[-1]).days > 7:
        out.append("里程碑之間隔了超過五週，或最後一個離結束太遠：發現落後時已經來不及")
    for i, m in enumerate(ms, 1):
        if not isinstance(m, dict) or empty(m.get("see"), 10) or empty(m.get("if_not"), 8):
            out.append(f"第 {i} 個里程碑：沒有寫看到什麼算數，或沒看到時要改變什麼")
        elif not re.search(r"\d", m["see"]):
            out.append(f"第 {i} 個里程碑沒有任何數字，大家會各自覺得達到了")
    return out


def check_board(p, text, notes):
    out, t = [], totals(p)
    size = len(re.sub(r"\s", "", text))
    if not 250 <= size <= 700:
        out.append(f"board.md 有 {size} 字，要在 250 到 700 之間")
    for v, unit in ((t["days"], "人日"), (t["cash"], "萬")):
        said = [float(x) for x in re.findall(rf"(\d+(?:\.\d+)?)\s*{unit}", text)]
        if not any(abs(x - v) <= 1 for x in said):
            out.append(f"board.md 沒有寫總共 {v:.0f} {unit}，或和 plan.json 不一致")
    target = json.loads((LAB / p["slo"]).read_text(encoding="utf-8"))["onsale"]["target"]
    if f"{target * 100:g}%" not in text:
        out.append(f"board.md 沒有寫開賣目標 {target * 100:g}%")
    for what, pat in (("一個請求（請支持、請決定、請同意）", r"請(支持|決定|同意|核准)"), ("不做的事", r"不做|先不|沒有要做"),
                      ("模擬不是保證", r"模擬"), ("還沒有證實的事", r"還沒|尚未|不知道|沒有測")):
        if not re.search(pat, text):
            out.append(f"board.md 沒有寫{what}")
    out += [f"board.md 寫了「{w}」，沒有人給得起" for w in ("保證不", "絕不會", "不會再發生", "萬無一失", "零事故") if w in text]
    done = re.search(r"行動項[^。\n]*?做完\s*(\d+)\s*件", text)
    if done and int(done[1]) != len(t["closed"]):
        out.append(f"board.md 說行動項做完 {done[1]} 件，照計畫是 {len(t['closed'])} 件")
    notes.append(f"行動項：未完成 {len(OPEN)} 件，照計畫做完 {len(t['closed'])} 件；沒做的：{'、'.join(a['id'] for a in OPEN if a['id'] not in t['closed']) or '無'}")
    return out


CHECKS = {"現況": check_now, "目標": check_slo, "人力": check_people, "現金": check_cash, "順序": check_order, "過載": check_overload,
          "告警": check_alerts, "到期": check_expiry, "還原": check_restore, "組織": check_org, "旺季": check_season, "說法": check_story}


def evaluate(p, board):
    """回傳 [(類別, 問題)] 與註記。任何一類沒有跑完，都是問題。"""
    if not isinstance(p, dict):
        return [("格式", "plan.json 不是一組欄位")], []
    if bad := check_form(p):
        return [("格式", x) for x in bad], []
    found, notes = [], []
    for name, fn in {**CHECKS, "董事會": lambda p, n: check_board(p, board, n)}.items():
        try:
            found += [(name, x) for x in fn(p, notes)]
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
            what = Path(e.filename).name if isinstance(e, OSError) and e.filename else e
            found.append((name, f"沒有檢查完，不算通過（{type(e).__name__}：{what}）"))
    return found, notes


def main(folder):
    try:
        plan = json.loads((Path(folder) / "plan.json").read_text(encoding="utf-8"))
        board = (Path(folder) / "board.md").read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        print(f"{folder}：讀不到，沒有評分（{type(e).__name__}）")
        return 2
    found, notes = evaluate(plan, board)
    print(f"{folder}：" + (f"{len(found)} 個問題" if found else "PASS"))
    show = 8 if found and found[0][0] == "格式" else len(found)
    for kind, x in found[:show]:
        print(f"  [{kind}] {x}")
    if len(found) > show:
        print(f"  還有 {len(found) - show} 個；格式填完才會跑模擬與重放")
    for x in notes:
        print(f"  · {x}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(max([main(x) for x in sys.argv[1:] or ["final/mine"]]))
