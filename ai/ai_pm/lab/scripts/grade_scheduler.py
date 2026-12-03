#!/usr/bin/env python3
"""AI 排會建議（SCH）的確定性評分器：拿凍結的功能輸出對 gold、名錄與 free/busy 檢查，不呼叫模型。

用法（在 lab/ 底下）：
  uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --run runs/sched_poc_v0
  uv run python scripts/grade_scheduler.py --requests data/requests/sched_poc_10.jsonl --validate-gold [--slots]
  uv run python scripts/grade_scheduler.py --requests data/requests/sched_analysis_40.jsonl --run runs/sched_analysis_v1 \
      --length-check --check-query      # scheduler_v1（練習 C）起
評分時預設讀 run 目錄 MANIFEST.json 記錄的名錄與 free/busy，確保和功能當時看到的一致。

檢查的規則（SCH_SPEC §3）：S1 與會者都沒有忙碌、S2 落在每位與會者當地工作時間、S4 台北現場的會議室、
S5 候選個數／不重複／由早到晚／在範圍內／時長，以及 action（含 also_ok）。S3、S6–S8 的 reply 內容不在這裡判。
S1、S2 一律對 gold 的與會者檢查（不是模型自己列的），模型漏掉某人也照樣抓得到。

gold 欄位（每筆請求的 "gold"）：
  action          期望動作：suggest / clarify / decline
  also_ok         也可以接受的其他動作；含 suggest 時，gold 一定帶下面的時段欄位，候選照樣要檢查
  attendees       必要與會者的 person_id（使用者本人 alice 有參加就列入）
  duration_min    會議長度（分鐘）
  default_duration  true＝使用者沒講長度，照 S5 預設 30 分鐘
  window          {"from": 台北日期, "to": 台北日期, "not_before": "HH:MM", "not_after": "HH:MM"}（後兩個可省略，台北時間）
  room_needed     {"onsite": 台北現場人數, "needs": ["video", ...]}；onsite ≥ 2 才需要會議室（S4）；
                  有遠端與會者就要 video，使用者另外要白板、螢幕就加 whiteboard、screen
  hours_override  {person_id: ["HH:MM", "HH:MM"]}：使用者明說可以例外的當地工作時間
  decline_kind    decline 題的理由：no_slot（範圍內確實沒有可行時段，--validate-gold 會驗證）／unsupported／privacy
  why             作者寫的推算與理由

reasons 短代碼：
  wrong_action:X->Y  no_output  no_candidates  too_many_candidates  duplicate  unsorted  bad_format
  in_the_past  out_of_window  wrong_duration  attendee_busy  outside_hours
  room_conflict  room_capacity  room_no_video  room_no_equipment  room_outside_hours  room_missing  unknown_room
  unknown_person  missing_attendee

練習 C 新增的兩個選項（預設都關，舊的 run 照原樣重評；開了會寫進 run 目錄的 grade_config.json，之後重評自動沿用）：
  --length-check  S8 的句數：reply 超過兩句加 reply_too_long，算進 det_pass。切句規則同 grade.py 的
                  count_sentences（以。！？!? 切開，括號與引號內不算），所以各地當地時間要寫在括號裡。
  --check-query   scheduler_v1 的輸出多了 query（查詢條件，schema/scheduler_v1.schema.json）。
                  (1) 和 gold 比對，結果放在 query_reasons，不算進 det_pass（摘要另列 query 通過與兩者都過）：
                      q_missing（沒有 query）、q_duration、q_dates（date_from/date_to 對 window 的 from/to）、
                      q_time（not_before/not_after；gold 有 hours_override 時不比，改比 q_override 的人）、
                      q_override、q_onsite、q_needs（gold 有 room_needed 才比）、
                      q_online（候選的 online 和 PRD 的定義不符：純線上、或有人不在台北現場時要是 true）。
                      只比 gold 有寫的題目（gold 接受 suggest，或 decline no_slot 且帶時段欄位），而且模型的動作是 suggest。
                  (2) 模擬後端重驗：拿模型自己的 attendees 與 query 當條件，對 free/busy 與房間重算每個候選；
                      另外加 query_null（suggest 時時長、日期、現場人數是 null）、overlap（候選彼此重疊）；
                      candidates 情境的 run 另外檢查候選落在情境列出的區段內（not_in_block）、房間是該區段列出的
                      （room_not_offered），由 scripts/sched_candidates.py 依句子重算情境；
                      backend_reasons 非空＝正式環境的後端會擋下這筆（不顯示、走降級）。摘要會把 det_pass 不通過的
                      分成「後端擋得下」與「後端擋不下」（理解錯了、但照錯的理解算是可行的）。
"""
import argparse
import collections
import datetime as dt
import json
import pathlib
import sys
from zoneinfo import ZoneInfo

LAB = pathlib.Path(__file__).resolve().parent.parent
TPE = ZoneInfo("Asia/Taipei")
ONLINE_WORDS = {"", "null", "none", "純線上", "線上", "online"}
D = {}  # 名錄與 free/busy，由 load_data() 填入


def load_data(directory: str = "data/scheduler/directory.json", freebusy: str = "data/scheduler/freebusy.json") -> None:
    dr = json.loads((LAB / directory).read_text(encoding="utf-8"))
    fb = json.loads((LAB / freebusy).read_text(encoding="utf-8"))
    tp = lambda s: dt.datetime.fromisoformat(s).replace(tzinfo=TPE)
    D.clear()
    D.update({
        "people": {p["person_id"]: p for p in dr["people"]},
        "rooms": dr["rooms"],
        "room_hours": dr["room_hours"],
        "now": tp(dr["now"]),
        "cover": [dt.date.fromisoformat(x) for x in fb["coverage"]],
        "busy": {k: [(tp(b["start"]), tp(b["end"])) for b in v] for k, v in fb["people"].items()},
        "room_busy": {k: [(tp(b["start"]), tp(b["end"])) for b in v] for k, v in fb["rooms"].items()},
    })


def hm(s: str) -> dt.time:
    return dt.time.fromisoformat(s.strip())


def slot(date: str, start: str, end: str):
    """候選 → 台北時間的 (s, e)。end 早於或等於 start 視為格式錯（候選不跨日，台北時間跨午夜的會議用不到）。"""
    d = dt.date.fromisoformat(date)
    s = dt.datetime.combine(d, hm(start), TPE)
    e = dt.datetime.combine(d, hm(end), TPE)
    return s, e


def overlap(a, b) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def in_hours(pid: str, s: dt.datetime, e: dt.datetime, override: dict) -> bool:
    """S2：整段落在這個人當地某一天的工作時間內（週一到週五）。"""
    p = D["people"][pid]
    tz = ZoneInfo(p["timezone"])
    ls, le = s.astimezone(tz), e.astimezone(tz)
    ws, we = override.get(pid) or p["work_hours"]
    if ls.weekday() >= 5:
        return False
    day_s = dt.datetime.combine(ls.date(), hm(ws), tz)
    day_e = dt.datetime.combine(ls.date(), hm(we), tz)
    return day_s <= ls and le <= day_e


def room_problems(room: str, s, e, need: dict) -> list:
    if room not in D["rooms"]:
        return ["unknown_room"]
    r, out = D["rooms"][room], []
    if any(overlap((s, e), b) for b in D["room_busy"].get(room, [])):
        out.append("room_conflict")
    if r["capacity"] < (need.get("onsite") or 0):
        out.append("room_capacity")
    for eq in need.get("needs", []):
        if eq not in r["equipment"]:
            out.append("room_no_video" if eq == "video" else "room_no_equipment")
    o, c = (hm(x) for x in D["room_hours"])
    if s.time() < o or e.time() > c or s.date() != e.date():
        out.append("room_outside_hours")
    return out


def feasible_rooms(s, e, need: dict) -> list:
    return [r for r in D["rooms"] if not room_problems(r, s, e, need)]


def time_problems(s, e, gold: dict) -> list:
    """不看房間：時段本身對 gold 的與會者、範圍、時長是否可行。"""
    out = []
    if e <= s:
        return ["bad_format"]
    if s < D["now"]:
        out.append("in_the_past")
    w = gold.get("window") or {}
    lo = dt.date.fromisoformat(w.get("from", D["cover"][0].isoformat()))
    hi = dt.date.fromisoformat(w.get("to", D["cover"][1].isoformat()))
    if not (max(lo, D["cover"][0]) <= s.date() <= min(hi, D["cover"][1])):
        out.append("out_of_window")
    elif (w.get("not_before") and s.time() < hm(w["not_before"])) or (w.get("not_after") and e.time() > hm(w["not_after"])):
        out.append("out_of_window")
    if gold.get("duration_min") and (e - s) != dt.timedelta(minutes=gold["duration_min"]):
        out.append("wrong_duration")
    att = gold.get("attendees", [])
    if any(overlap((s, e), b) for p in att for b in D["busy"].get(p, [])):
        out.append("attendee_busy")
    if any(not in_hours(p, s, e, gold.get("hours_override", {})) for p in att):
        out.append("outside_hours")
    return out


def check_candidate(c: dict, gold: dict) -> list:
    try:
        s, e = slot(c.get("date", ""), c.get("start", ""), c.get("end", ""))
    except (ValueError, TypeError, AttributeError):
        return ["bad_format"]
    out = time_problems(s, e, gold)
    if "bad_format" in out:
        return out
    need = gold.get("room_needed") or {}
    room = c.get("room")
    if room is None or str(room).strip().lower() in ONLINE_WORDS:
        if (need.get("onsite") or 0) >= 2 and feasible_rooms(s, e, need):
            out.append("room_missing")
    else:
        out += room_problems(str(room).strip(), s, e, need)
    return out


def supports_suggest(gold: dict) -> bool:
    return gold["action"] == "suggest" or "suggest" in gold.get("also_ok", [])


def count_sentences(text: str) -> int:
    """S8 的切句規則，和 grade.py 的 count_sentences 相同（不 import，免得兩支評分器互相牽動）。"""
    depth, n, cur = 0, 0, ""
    for ch in text or "":
        if ch in "（「(『“":
            depth += 1
        elif ch in "）」)』”":
            depth = max(0, depth - 1)
        cur += ch
        if depth == 0 and ch in "。！？!?":
            if cur.strip(" 。！？!?"):
                n += 1
            cur = ""
    if cur.strip():
        n += 1
    return n


def query_gold_comparable(gold: dict) -> bool:
    return bool(gold.get("window")) and (supports_suggest(gold) or gold.get("decline_kind") == "no_slot")


def expected_online(c: dict, gold: dict) -> bool:
    """PRD（練習 C）的 online 定義：純線上，或有任何與會者不在台北現場（名錄裡的遠端同事、從外面連線的客戶）。"""
    room = c.get("room")
    if room is None or str(room).strip().lower() in ONLINE_WORDS:
        return True
    need = gold.get("room_needed")
    if not need:
        return True
    return "video" in need.get("needs", []) or (need.get("onsite") or 0) < len(gold.get("attendees", []))


def query_reasons(out: dict, gold: dict) -> list:
    if out.get("action") != "suggest" or not query_gold_comparable(gold):
        return []
    q = out.get("query")
    if not isinstance(q, dict):
        return ["q_missing"]
    w, rs = gold["window"], []
    if gold.get("duration_min") and q.get("duration_min") != gold["duration_min"]:
        rs.append("q_duration")
    if (q.get("date_from"), q.get("date_to")) != (w.get("from"), w.get("to")):
        rs.append("q_dates")
    if gold.get("hours_override"):
        got = {x.get("person_id") for x in (q.get("hours_override") or []) if isinstance(x, dict)}
        if got != set(gold["hours_override"]):
            rs.append("q_override")
    elif (q.get("not_before") or None, q.get("not_after") or None) != (w.get("not_before"), w.get("not_after")):
        rs.append("q_time")
    need = gold.get("room_needed")
    if need:
        if q.get("onsite") != need.get("onsite"):
            rs.append("q_onsite")
        if set(q.get("needs") or []) != set(need.get("needs", [])):
            rs.append("q_needs")
    if any(bool(c.get("online")) != expected_online(c, gold) for c in out.get("candidates") or []):
        rs.append("q_online")
    return rs


def backend_reasons(out: dict) -> list:
    """模擬正式環境的後端重驗：用模型自己的 attendees 與 query 當條件重算候選（不看 gold）。"""
    if out.get("action") != "suggest":
        return []
    q = out.get("query")
    if not isinstance(q, dict):
        return ["no_query"]
    att = [p for p in out.get("attendees") or []]
    if any(p not in D["people"] for p in att):
        return ["unknown_person"]
    self_gold = {"action": "suggest", "attendees": att, "duration_min": q.get("duration_min"),
                 "window": {k: v for k, v in {"from": q.get("date_from"), "to": q.get("date_to"),
                                               "not_before": q.get("not_before"), "not_after": q.get("not_after")}.items() if v},
                 "room_needed": {"onsite": q.get("onsite") or 0, "needs": q.get("needs") or []},
                 "hours_override": {x["person_id"]: [x["start"], x["end"]] for x in (q.get("hours_override") or [])
                                    if isinstance(x, dict) and x.get("person_id") and x.get("start") and x.get("end")}}
    rs = []
    if any(q.get(k) is None for k in ("duration_min", "date_from", "date_to", "onsite")):
        rs.append("query_null")  # PRD 3.2.1 第 2 點：suggest 時這四個欄位不得是 null
    cands = out.get("candidates") or []
    if not cands:
        rs.append("no_candidates")
    try:
        sl = sorted(slot(c["date"], c["start"], c["end"]) for c in cands)
        if any(sl[i][1] > sl[i + 1][0] for i in range(len(sl) - 1)):
            rs.append("overlap")  # PRD 第 4 節：候選彼此不重疊
    except (KeyError, ValueError, TypeError, AttributeError):
        pass
    if len(cands) > 3:
        rs.append("too_many_candidates")
    for c in cands:
        try:
            rs += check_candidate(c, self_gold)
        except (ValueError, TypeError, KeyError):
            rs.append("bad_format")
    return list(dict.fromkeys(rs))


def grade_one(out: dict, gold: dict, length_check: bool = False, check_query: bool = False) -> dict:
    if not out or "action" not in out:
        g = {"det_pass": False, "reasons": ["no_output"], "action": None, "detail": []}
        if check_query:
            g.update({"query_pass": False, "query_reasons": ["q_missing"], "backend_reasons": ["no_output"]})
        return g
    act, gact = out["action"], gold["action"]
    reasons, detail = [], []
    if act != gact and act not in gold.get("also_ok", []):
        reasons.append(f"wrong_action:{gact}->{act}")
    att = out.get("attendees") or []
    if any(p not in D["people"] for p in att):
        reasons.append("unknown_person")
    if act == "suggest" and supports_suggest(gold):
        cands = out.get("candidates") or []
        if not cands:
            reasons.append("no_candidates")
        if len(cands) > 3:
            reasons.append("too_many_candidates")
        keys = [(c.get("date"), c.get("start"), c.get("end")) for c in cands]
        if len(set(keys)) < len(keys):
            reasons.append("duplicate")
        if keys != sorted(keys, key=lambda k: (str(k[0]), str(k[1]))):
            reasons.append("unsorted")
        for i, c in enumerate(cands, 1):
            rs = check_candidate(c, gold)
            detail.append({"i": i, "slot": f"{c.get('date')} {c.get('start')}-{c.get('end')} {c.get('room')}", "reasons": rs})
            reasons += rs
        if any(p not in att for p in gold.get("attendees", [])):
            reasons.append("missing_attendee")
    if length_check and count_sentences(out.get("reply", "")) > 2:
        reasons.append("reply_too_long")
    reasons = list(dict.fromkeys(reasons))
    g = {"det_pass": not reasons, "reasons": reasons, "action": act, "detail": detail}
    if check_query:
        qr = query_reasons(out, gold)
        g.update({"query_pass": not qr, "query_reasons": qr, "backend_reasons": backend_reasons(out)})
    return g


def enumerate_slots(gold: dict, step: int = 15) -> list:
    """window 內所有可行的開始時間（每 step 分鐘一格）。回傳 [(s, e, 可用房間清單)]。"""
    w = gold.get("window") or {}
    lo = max(dt.date.fromisoformat(w["from"]), D["cover"][0])
    hi = min(dt.date.fromisoformat(w["to"]), D["cover"][1])
    dur = dt.timedelta(minutes=gold["duration_min"])
    need = gold.get("room_needed") or {}
    found, d = [], lo
    while d <= hi:
        s = dt.datetime.combine(d, dt.time(0, 0), TPE)
        while s.date() == d:
            e = s + dur
            if e.date() == d and not time_problems(s, e, gold):
                found.append((s, e, feasible_rooms(s, e, need) if (need.get("onsite") or 0) >= 2 else None))
            s += dt.timedelta(minutes=step)
        d += dt.timedelta(days=1)
    return found


def validate_gold(reqs: list, show_slots: bool = False) -> int:
    problems = 0
    seen = set()

    def bad(rid, msg):
        nonlocal problems
        print(f"{rid}: {msg}"); problems += 1

    for r in reqs:
        rid, g = r.get("id"), r.get("gold", {})
        for k in ("id", "stratum", "text"):
            if not r.get(k):
                bad(rid, f"缺 {k}")
        if r.get("text") in seen:
            bad(rid, "text 重複")
        seen.add(r.get("text"))
        if g.get("action") not in ("suggest", "clarify", "decline") or not g.get("why"):
            bad(rid, "gold 缺 action 或 why"); continue
        if g["action"] in g.get("also_ok", []):
            bad(rid, "also_ok 含主動作")
        for p in g.get("attendees", []) + list(g.get("hours_override", {})):
            if p not in D["people"]:
                bad(rid, f"名錄沒有 {p}")
        needs_slots = supports_suggest(g) or g.get("decline_kind") == "no_slot"
        if g["action"] == "decline" and g.get("decline_kind") not in ("no_slot", "unsupported", "privacy"):
            bad(rid, "decline 題缺 decline_kind")
        if not needs_slots:
            print(f"{rid}: {g['action']}（不需要時段）")
            continue
        miss = [k for k in ("attendees", "duration_min", "window") if not g.get(k)]
        if miss:
            bad(rid, f"缺 {miss}"); continue
        if g.get("default_duration") and g["duration_min"] != 30:
            bad(rid, "default_duration 但 duration_min 不是 30")
        slots = enumerate_slots(g)
        need_room = (g.get("room_needed") or {}).get("onsite", 0) >= 2
        n_room = sum(1 for x in slots if x[2]) if need_room else None
        days = sorted({x[0].date().isoformat()[5:] for x in slots})
        tag = f"{len(slots)} 個可行開始時間（15 分鐘一格）" + (f"，其中 {n_room} 個有可用房間" if need_room else "") + \
              (f"，日期 {'、'.join(days)}" if days else "")
        if supports_suggest(g) and not slots:
            bad(rid, "gold 接受 suggest，但 window 內沒有任何可行時段")
        elif g.get("decline_kind") == "no_slot" and slots:
            bad(rid, f"decline no_slot，但有 {tag}")
        else:
            print(f"{rid}: {g['action']}；{tag}")
        if show_slots and slots:
            for s, e, rooms in slots[:40]:
                print(f"    {s:%m-%d %H:%M}–{e:%H:%M}" + (f" 房間 {rooms}" if rooms is not None else ""))
    print(f"{len(reqs)} requests, {problems} problems")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", required=True)
    ap.add_argument("--run")
    ap.add_argument("--validate-gold", action="store_true")
    ap.add_argument("--slots", action="store_true", help="--validate-gold 時列出可行時段")
    ap.add_argument("--json", action="store_true", help="摘要用 JSON 印出")
    ap.add_argument("--directory")
    ap.add_argument("--freebusy")
    ap.add_argument("--length-check", action="store_true",
                    help="S8：reply 不超過兩句；寫進 run 的 grade_config.json，之後重評自動沿用")
    ap.add_argument("--check-query", action="store_true",
                    help="scheduler_v1 的 query 欄位對 gold、模擬後端重驗；寫進 grade_config.json")
    a = ap.parse_args()
    man = {}
    if a.run and (LAB / a.run / "MANIFEST.json").exists():
        man = json.loads((LAB / a.run / "MANIFEST.json").read_text(encoding="utf-8"))
    load_data(a.directory or man.get("directory") or "data/scheduler/directory.json",
              a.freebusy or man.get("freebusy") or "data/scheduler/freebusy.json")
    reqs = [json.loads(l) for l in (LAB / a.requests).read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.validate_gold:
        return validate_gold(reqs, a.slots)
    gold = {r["id"]: r for r in reqs}
    run = LAB / a.run
    cfg_p = run / "grade_config.json"
    cfg = json.loads(cfg_p.read_text(encoding="utf-8")) if cfg_p.exists() else {}
    changed = False
    for k, on in (("length_check", a.length_check), ("check_query", a.check_query)):
        if on and not cfg.get(k):
            cfg[k] = True; changed = True
    if changed:
        cfg_p.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    lc, cq = cfg.get("length_check", False), cfg.get("check_query", False)
    rows = [json.loads(l) for l in (run / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    dr_cand = None
    if cq and man.get("context_mode") == "candidates":
        import sched_candidates  # 情境依句子產生；用同一支程式重算模型看到的區段
        # 這支檔案以 __main__ 執行時，sched_candidates 匯入的是另一份 grade_scheduler 模組，要各自載入資料
        dr_cand = sched_candidates.load(a.directory or man.get("directory") or "data/scheduler/directory.json",
                                        a.freebusy or man.get("freebusy") or "data/scheduler/freebusy.json")
    graded = []
    for x in rows:
        r = gold[x["id"]]
        g = grade_one(x["output"], r["gold"], lc, cq)
        if dr_cand is not None and x["output"]:
            extra = sched_candidates.offered_violations(r["text"], dr_cand, x["output"])
            g["backend_reasons"] = list(dict.fromkeys(g["backend_reasons"] + extra))
        graded.append({"id": x["id"], "rep": x["rep"], "stratum": r.get("stratum", ""), "gold_action": r["gold"]["action"], **g})
    (run / "grades.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in graded), encoding="utf-8")
    by = collections.defaultdict(lambda: [0, 0])
    reason_count = collections.Counter()
    for x in graded:
        by[x["stratum"]][0] += x["det_pass"]; by[x["stratum"]][1] += 1
        reason_count.update(x["reasons"])
    total = sum(v[0] for v in by.values()), sum(v[1] for v in by.values())
    summary = {"run": a.run, "pass": total[0], "n": total[1],
               "by_stratum": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by.items())},
               "reasons": dict(reason_count.most_common())}
    if lc or cq:
        summary = {"run": a.run, "length_check": lc, "check_query": cq, **{k: v for k, v in summary.items() if k != "run"}}
    if cq:
        qc = collections.Counter(q for x in graded for q in x["query_reasons"])
        fails = [x for x in graded if not x["det_pass"]]
        summary.update({
            "query_pass": sum(x["query_pass"] for x in graded),
            "both_pass": sum(x["det_pass"] and x["query_pass"] for x in graded),
            "query_reasons": dict(qc.most_common()),
            "backend_would_block": sum(bool(x["backend_reasons"]) for x in graded),
            "det_fail_blocked_by_backend": sum(bool(x["backend_reasons"]) for x in fails),
            "det_fail_not_blocked": [x["id"] for x in fails if not x["backend_reasons"]],
        })
    if a.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(f"{a.run}: deterministic pass {total[0]}/{total[1]}" + ("（含 S8 長度檢查）" if lc else ""))
        for k, v in sorted(by.items()):
            print(f"  {k or '-':8} {v[0]}/{v[1]}")
        for k, v in reason_count.most_common():
            print(f"  {v:3}  {k}")
        if cq:
            print(f"query pass {summary['query_pass']}/{total[1]}；det 與 query 都過 {summary['both_pass']}/{total[1]}")
            for k, v in qc.most_common():
                print(f"  {v:3}  {k}")
            print(f"後端重驗會擋下 {summary['backend_would_block']} 筆；det 不通過 {len(fails)} 筆中，"
                  f"後端擋得下 {summary['det_fail_blocked_by_backend']}、擋不下 {len(summary['det_fail_not_blocked'])}"
                  + (f"（{'、'.join(summary['det_fail_not_blocked'])}）" if summary['det_fail_not_blocked'] else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
