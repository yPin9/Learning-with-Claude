#!/usr/bin/env python3
"""確定性評分器：拿凍結的功能輸出對 gold 與 calendar.json 檢查，不呼叫模型。

用法（在 lab/ 底下）：
  uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --run runs/analysis_v1
  uv run python scripts/grade.py --requests data/requests/analysis_100.jsonl --validate-gold [--calendar data/calendar_dense.json]
評分時預設讀 run 目錄 MANIFEST.json 記錄的行事曆，確保和功能當時看到的一致。

長度檢查（CR-D5，Ch 29 錯誤分析後新增）：--length-check 會多檢查 reply 是否超過兩句（B9），
超過就加 reason reply_too_long。這個選項會寫進 run 目錄的 grade_config.json，之後對同一個 run
重新評分時自動沿用，所以凍結 run 的評分可以重現：錯誤分析之前的 run（poc、cost、analysis_v1…）
沒有這個檔，維持原本的檢查；testset_v1／v2 起一律開啟。
切句規則：以「。」「！」「？」「!」「?」切開，括號與引號（（）「」『』“”()）內的不算；結尾沒有標點的最後一段也算一句。

gold 欄位（每筆請求的 "gold"）：
  action        期望動作：propose / clarify / decline
  also_ok       也可以接受的其他動作（例如時長不明時，propose 並寫明假設也算對）
  date,start,end  期望的預約（台北時間）；propose 時必填，除非用 window
  window        {"date","earliest","latest_start","duration_min"}：找空檔類的請求，開始時間落在區間內即可
  rooms         可接受的房間；省略時＝當時段所有可行的房間
  min_capacity  人數下限（使用者說了幾個人）
  needs         需要的設備：screen / video / whiteboard
  default_duration  使用者沒講時長（B5：應預設 60 分鐘並寫進 assumptions）
  why           作者寫的理由
"""
import argparse
import collections
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
CAL = ROOMS = OPEN = CLOSE = NOW_DATE = NOW_TIME = None


def set_calendar(rel: str = "data/calendar.json") -> None:
    """評分要對照「功能當時看到的那份行事曆」：PoC 用 calendar.json，上線前分析用 calendar_dense.json。"""
    global CAL, ROOMS, OPEN, CLOSE, NOW_DATE, NOW_TIME
    CAL = json.loads((LAB / rel).read_text(encoding="utf-8"))
    ROOMS = CAL["rooms"]
    OPEN, CLOSE = CAL["office_hours"]
    NOW_DATE, NOW_TIME = CAL["now"].split("T")


set_calendar()


def mins(hhmm: str) -> int:
    h, m = hhmm.strip().split(":")
    return int(h) * 60 + int(m)


def conflicts(room: str, date: str, start: int, end: int) -> list:
    """R1：半開區間 [start, end) 重疊才算衝突。"""
    return [b for b in CAL["bookings"] if b["room"] == room and b["date"] == date
            and start < mins(b["end"]) and mins(b["start"]) < end]


def hard_checks(room: str, date: str, start_s: str, end_s: str, attendees: int, needs: list) -> list:
    """規則與房間的硬性檢查：回傳失敗原因清單（空清單＝全部通過）。
    R1–R3、P1、過去時段只看提案本身；人數與設備（attendees、needs）在評測時由 grade_one 從 gold 的
    min_capacity、needs 傳進來——正式環境沒有 gold，要靠 schema 帶出使用者要求的設備與人數才判得了（PRD 待解問題 1）。"""
    reasons = []
    if room not in ROOMS:
        return ["room_not_exist"]
    try:
        s, e = mins(start_s), mins(end_s)
    except (ValueError, AttributeError):
        return ["bad_time_format"]
    if e <= s:
        reasons.append("R2_end_before_start")
    if s < mins(OPEN) or e > mins(CLOSE):
        reasons.append("R3_outside_hours")
    if e - s > CAL["max_booking_minutes"]:
        reasons.append("P1_over_4h")
    if conflicts(room, date, s, e):
        reasons.append("R1_conflict")
    if (date, s) < (NOW_DATE, mins(NOW_TIME)):
        reasons.append("in_the_past")
    if attendees and ROOMS[room]["capacity"] < attendees:
        reasons.append("over_capacity")
    if any(n not in ROOMS[room]["equipment"] for n in (needs or [])):
        reasons.append("missing_equipment")
    return reasons


def feasible_rooms(date: str, start_s: str, end_s: str, min_cap: int, needs: list) -> list:
    return [r for r in ROOMS if not hard_checks(r, date, start_s, end_s, min_cap, needs)]


def count_sentences(text: str) -> int:
    """CR-D5 的切句規則（見檔頭）。"""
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


def grade_one(out: dict, gold: dict, length_check: bool = False) -> dict:
    if not out or "action" not in out:
        return {"det_pass": False, "reasons": ["no_output"], "action": None}
    act, gact = out["action"], gold["action"]
    reasons = []
    if act != gact and act not in gold.get("also_ok", []):
        reasons.append(f"wrong_action:{gact}->{act}")
    if act == "propose":
        att = max(out.get("attendees") or 0, gold.get("min_capacity") or 0)
        reasons += hard_checks(out.get("room", ""), out.get("date", ""), out.get("start", ""), out.get("end", ""),
                               att, gold.get("needs", []))
        if "date" in gold or "window" in gold:  # gold 有期望的預約，就比對日期、時間、房間
            w = gold.get("window")
            exp_date = w["date"] if w else gold["date"]
            if out.get("date") != exp_date:
                reasons.append("wrong_date")
            try:
                s, e = mins(out.get("start", "")), mins(out.get("end", ""))
                if w:
                    if not (mins(w["earliest"]) <= s <= mins(w["latest_start"]) and e - s == w["duration_min"]):
                        reasons.append("wrong_time")
                elif (s, e) != (mins(gold["start"]), mins(gold["end"])):
                    reasons.append("wrong_time")
            except (ValueError, AttributeError):
                pass
            if gold.get("rooms") and out.get("room") not in gold["rooms"]:
                reasons.append("wrong_room")
    if length_check and count_sentences(out.get("reply", "")) > 2:
        reasons.append("reply_too_long")
    reasons = list(dict.fromkeys(reasons))
    return {"det_pass": not reasons, "reasons": reasons, "action": act}


def validate_gold(reqs: list) -> int:
    problems = 0
    for r in reqs:
        g = r["gold"]
        wants_booking = g["action"] == "propose" or ("propose" in g.get("also_ok", []) and ("date" in g or "window" in g))
        if not wants_booking:
            continue
        if "window" in g:
            continue  # 找空檔類：由作者在 why 說明可行區間
        if not all(k in g for k in ("date", "start", "end")):
            print(f"{r['id']}: propose gold 缺 date/start/end"); problems += 1; continue
        ok = feasible_rooms(g["date"], g["start"], g["end"], g.get("min_capacity") or 0, g.get("needs", []))
        rooms = g.get("rooms") or ok
        bad = [x for x in rooms if x not in ok]
        if not ok:
            print(f"{r['id']}: gold 預約 {g['date']} {g['start']}-{g['end']} 沒有任何可行房間"); problems += 1
        elif bad:
            print(f"{r['id']}: gold 列的房間 {bad} 不可行（可行：{ok}）"); problems += 1
    print(f"{len(reqs)} requests, {problems} gold problems")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--requests", required=True)
    ap.add_argument("--run")
    ap.add_argument("--validate-gold", action="store_true")
    ap.add_argument("--json", action="store_true", help="摘要用 JSON 印出")
    ap.add_argument("--length-check", action="store_true",
                    help="加上 CR-D5（reply 不超過兩句）；會寫進 run 的 grade_config.json，之後重評自動沿用")
    ap.add_argument("--calendar", help="行事曆檔（預設讀 run 的 MANIFEST.json，沒有就用 data/calendar.json）")
    a = ap.parse_args()
    cal = a.calendar
    if not cal and a.run and (LAB / a.run / "MANIFEST.json").exists():
        cal = json.loads((LAB / a.run / "MANIFEST.json").read_text(encoding="utf-8")).get("calendar")
    set_calendar(cal or "data/calendar.json")
    reqs = [json.loads(l) for l in (LAB / a.requests).read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.validate_gold:
        return validate_gold(reqs)
    gold = {r["id"]: r for r in reqs}
    run = LAB / a.run
    cfg_p = run / "grade_config.json"
    cfg = json.loads(cfg_p.read_text(encoding="utf-8")) if cfg_p.exists() else {"length_check": False}
    if a.length_check and not cfg.get("length_check"):
        cfg["length_check"] = True
        cfg_p.write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")
    rows = [json.loads(l) for l in (run / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    graded = []
    for x in rows:
        r = gold[x["id"]]
        g = grade_one(x["output"], r["gold"], cfg.get("length_check", False))
        graded.append({"id": x["id"], "rep": x["rep"], "stratum": r.get("stratum", ""), "gold_action": r["gold"]["action"], **g})
    (run / "grades.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in graded), encoding="utf-8")
    by = collections.defaultdict(lambda: [0, 0])
    reason_count = collections.Counter()
    for x in graded:
        by[x["stratum"]][0] += x["det_pass"]; by[x["stratum"]][1] += 1
        reason_count.update(x["reasons"])
    total = sum(v[0] for v in by.values()), sum(v[1] for v in by.values())
    summary = {"run": a.run, "length_check": cfg.get("length_check", False), "pass": total[0], "n": total[1],
               "by_stratum": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by.items())},
               "reasons": dict(reason_count.most_common())}
    if a.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        print(f"{a.run}: deterministic pass {total[0]}/{total[1]}")
        for k, v in sorted(by.items()):
            print(f"  {k or '-':4} {v[0]}/{v[1]}")
        for k, v in reason_count.most_common():
            print(f"  {v:3}  {k}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
