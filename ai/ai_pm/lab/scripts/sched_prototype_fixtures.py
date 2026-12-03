#!/usr/bin/env python3
"""練習 D 排會原型的假資料：從凍結的功能呼叫輸出摘出來，不呼叫模型。

  uv run python scripts/sched_prototype_fixtures.py            # 寫出 artifacts/practice-d/prototype/fixtures.json
  uv run python scripts/sched_prototype_fixtures.py --check    # 重算並和現有檔案比對（不一致 exit 1）

- 模型輸出（action、candidates、attendees、query、assumptions、question、reply）一字不改，取自
  runs/sched_analysis_v1/results.jsonl（配方 F、claude-haiku-5-5、prompts/scheduler_v1.md、candidates 情境、2026-12-03）。
- 只挑確定性檢查（含長度）與查詢條件檢查都通過的題目（runs/sched_analysis_v1/grades.jsonl 的 det_pass、query_pass），
  原型要回答的是「主辦人看卡片能不能做決定」，不是「模型會錯在哪」（那是練習 E）。
- `backend` 是後端（確定性程式）照 PRD 3.1「卡片由後端畫」算出來的東西，不是模型輸出：
  每位與會者的當地時間（zoneinfo＋data/scheduler/directory.json）、是否在當地工作時間內、
  房間的容量與設備、online（PRD 第 4 節的後端算法）、每張卡的「為什麼列這個時段」事實句。
  schema 沒有「每個候選的推薦理由」欄位，模型只有一段 reply；這個缺口交給 artifacts/practice-d/handoff.md。
- 後端重驗結果取自 grades.jsonl 的 backend_reasons（grade_scheduler.py --check-query 的模擬重驗）；這 40 筆一筆都沒被擋，
  所以原型沒有「後端擋下 AI 輸出」的真實素材。
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import sys
from zoneinfo import ZoneInfo

LAB = pathlib.Path(__file__).resolve().parent.parent
OUT = LAB / "artifacts" / "practice-d" / "prototype" / "fixtures.json"
RUN = "runs/sched_analysis_v1"
REQS = "data/requests/sched_analysis_40.jsonl"
DIRECTORY = "data/scheduler/directory.json"

# (id, 在原型裡扮演什麼)；第一筆是主要路徑
CASES = [
    ("SA07", "suggest：三地（台北、東京、倫敦）、三個候選、台北只有使用者一人 → 純線上（主要路徑）"),
    ("SA25", "suggest：台北現場 4 人＋倫敦遠端 → 有視訊的 Tokyo 房、兩個候選"),
    ("SA22", "suggest：使用者指定的 Seoul 房沒有視訊 → 改給 Tokyo 房並說明"),
    ("SA06", "suggest：三地（台北、首爾、倫敦）＋台北現場 2 人，整週只有一個候選"),
    ("SA08", "suggest：使用者明說晚上可以在家上線（hours_override）→ 工作時間外的候選"),
    ("SA14", "clarify：名錄裡有兩位 Ken"),
    ("SA16", "decline：首爾＋倫敦 Oliver，兩天內沒有共同上班時間，建議誰在工作時間外配合"),
    ("SA18", "decline：台北＋紐約完全沒有共同上班時間"),
]

OFFICE_LABEL = {"Asia/Taipei": "台北", "Asia/Tokyo": "東京", "Asia/Seoul": "首爾",
                "Europe/London": "倫敦", "America/New_York": "紐約"}
WEEKDAY = "一二三四五六日"


def load_jsonl(p: pathlib.Path) -> dict[str, dict]:
    return {json.loads(l)["id"]: json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}


def to_local(date: str, hhmm: str, tz: str) -> dt.datetime:
    t = dt.datetime.fromisoformat(f"{date}T{hhmm}").replace(tzinfo=ZoneInfo("Asia/Taipei"))
    return t.astimezone(ZoneInfo(tz))


def card_facts(c: dict, out: dict, people: dict, rooms: dict, eq_names: dict, requester: str) -> dict:
    q = out.get("query") or {}
    overrides = {h["person_id"]: h for h in q.get("hours_override") or []}
    rows, outside = [], []
    for pid in out["attendees"]:
        p = people[pid]
        s, e = to_local(c["date"], c["start"], p["timezone"]), to_local(c["date"], c["end"], p["timezone"])
        lo, hi = p["work_hours"]
        in_hours = (s.weekday() < 5 and f"{s:%H:%M}" >= lo and f"{e:%H:%M}" <= hi and s.date() == e.date())
        rows.append({
            "person_id": pid, "name": p["name"], "office": p["office"], "timezone": p["timezone"],
            "local_date": f"{s:%Y-%m-%d}", "local_weekday": WEEKDAY[s.weekday()],
            "local_start": f"{s:%H:%M}", "local_end": f"{e:%H:%M}",
            "in_work_hours": in_hours,
            "override": overrides.get(pid),
        })
        if not in_hours:
            outside.append("你" if pid == requester else p["name"])
    taipei = [pid for pid in out["attendees"] if people[pid]["timezone"] == "Asia/Taipei"]
    remote = [pid for pid in out["attendees"] if people[pid]["timezone"] != "Asia/Taipei"]
    onsite = q.get("onsite")
    needs = q.get("needs") or []
    # PRD 第 4 節：online 由後端自己算
    online = (c["room"] is None or bool(remote) or (onsite is not None and onsite < len(taipei)) or "video" in needs)
    reasons = []
    n = len(out["attendees"])
    if outside:
        reasons.append(f"{n} 位這段都沒有忙碌；{'、'.join(outside)}在當地工作時間外，是句子裡明說可以的")
    else:
        reasons.append(f"{n} 位這段都沒有忙碌，也都在各自當地的工作時間內")
    room = None
    if c["room"]:
        r = rooms[c["room"]]
        room = {"name": c["room"], "capacity": r["capacity"],
                "equipment": [eq_names[x] for x in r["equipment"]]}
        why = f"{c['room']} 房容量 {r['capacity']} 人，夠台北現場 {onsite} 人"
        if remote:
            why += "；有視訊設備，遠端的人連得進來" if "video" in r["equipment"] else "；沒有視訊設備"
        reasons.append(why)
    elif onsite is not None and onsite < 2:
        reasons.append(f"台北現場 {onsite} 人，不訂會議室，開線上會議連結")
    else:
        reasons.append("這段沒有合格的會議室，只能純線上")
    d = dt.date.fromisoformat(c["date"])
    return {"date": c["date"], "weekday": WEEKDAY[d.weekday()], "start": c["start"], "end": c["end"],
            "duration_min": int((to_local(c["date"], c["end"], "Asia/Taipei") - to_local(c["date"], c["start"], "Asia/Taipei")).seconds / 60),
            "local_times": rows, "room": room, "online": online, "reasons": reasons}


def build() -> dict:
    directory = json.loads((LAB / DIRECTORY).read_text(encoding="utf-8"))
    people = {p["person_id"]: p for p in directory["people"]}
    rooms, eq_names = directory["rooms"], directory["equipment_names"]
    res = load_jsonl(LAB / RUN / "results.jsonl")
    grades = load_jsonl(LAB / RUN / "grades.jsonl")
    reqs = load_jsonl(LAB / REQS)
    cases = []
    for cid, role in CASES:
        r, g = res[cid], grades[cid]
        if not (g["det_pass"] and g["query_pass"]):
            raise SystemExit(f"{cid} 沒有通過確定性檢查或查詢條件檢查，不該當原型的假資料")
        out = r["output"]
        backend = {
            "recheck_reasons": g["backend_reasons"],
            "attendee_names": {pid: people[pid]["name"] for pid in out.get("attendees") or [] if pid in people},
            "cards": [card_facts(c, out, people, rooms, eq_names, directory["requester"]) for c in out.get("candidates") or []],
        }
        cases.append({
            "id": cid,
            "role_in_prototype": role,
            "stratum": reqs[cid]["stratum"],
            "text": reqs[cid]["text"],
            "model_output": out,
            "model": r["model"],
            "duration_ms": r["duration_ms"],
            "backend": backend,
        })
    return {
        "_notice": "由 scripts/sched_prototype_fixtures.py 產生，不要手改。model_output 是凍結的功能呼叫輸出原文（配方 F，"
                   "claude-haiku-5-5，prompts/scheduler_v1.md，candidates 情境，runs/sched_analysis_v1，2026-12-03）；"
                   "backend 是後端（確定性程式）算的，不是模型輸出。名錄與忙碌資料全部是合成的。",
        "source_run": RUN,
        "tenant": directory["tenant"],
        "requester": directory["requester"],
        "now": directory["now"],
        "now_weekday": directory["now_weekday"],
        "timezone": directory["timezone"],
        "rooms": rooms,
        "equipment_names": eq_names,
        "office_labels": OFFICE_LABEL,
        "cases": cases,
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = json.dumps(build(), ensure_ascii=False, indent=1) + "\n"
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("OK" if same else "DIFF", OUT.relative_to(LAB))
        return 0 if same else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print("wrote", OUT.relative_to(LAB))
    return 0


if __name__ == "__main__":
    sys.exit(main())
