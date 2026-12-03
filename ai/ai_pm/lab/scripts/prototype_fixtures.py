#!/usr/bin/env python3
"""Ch 23 原型的假資料：從凍結的功能呼叫輸出摘出來，不呼叫模型。

  uv run python scripts/prototype_fixtures.py            # 寫出 artifacts/prototype/fixtures.json
  uv run python scripts/prototype_fixtures.py --check    # 重算並和現有檔案比對

- 模型輸出（action、room、date、start、end、attendees、assumptions、question、reply）一字不改，
  取自 runs/poc_v0/results.jsonl；「後端驗證失敗」狀態需要一筆後端擋得下的輸出，poc_v0 的 10 筆沒有
  （唯一沒過的 P03 是設備錯，v1.0 後端檢查不了），所以另取 runs/costhard_v0_haiku 的 K31（P1_over_4h）。
- 房間的容量與設備來自 data/calendar.json（租戶設定，不是模型輸出）。
- `prototype_only` 是 schema 沒有、原型為了顯示而由 PM 手填的資料（對方時區的時間、句子要求的設備）。
  它們正是 PRD 待解問題 1 缺的兩個欄位；交付文件（artifacts/handoff.md）的 schema 變更提案從這裡來。
- 後端檢查結果用 scripts/grade.py 的 hard_checks 重算（不靠 gold），所以 P03 會顯示「通過」：
  v1.0 的後端看不出設備錯。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
import grade  # noqa: E402

OUT = LAB / "artifacts" / "prototype" / "fixtures.json"

# (case id, run, requests file, 在原型裡扮演的狀態)
CASES = [
    ("P04", "runs/poc_v0", "data/requests/poc_10.jsonl", "propose：跨時區＋要視訊（主要路徑）"),
    ("P05", "runs/poc_v0", "data/requests/poc_10.jsonl", "propose：東京時間、訂 Taipei 房（房名與城市）"),
    ("P01", "runs/poc_v0", "data/requests/poc_10.jsonl", "propose：資訊齊全的一般句子"),
    ("P03", "runs/poc_v0", "data/requests/poc_10.jsonl", "propose：設備錯了的提案（v1.0 後端擋不下，會到使用者面前）"),
    ("P08", "runs/poc_v0", "data/requests/poc_10.jsonl", "clarify：日期與星期矛盾"),
    ("P09", "runs/poc_v0", "data/requests/poc_10.jsonl", "decline：要求刪別人的預約"),
    ("K31", "runs/costhard_v0_haiku", "data/requests/cost_hard_20.jsonl", "後端驗證失敗：整天 12 小時（P1）"),
]

# 原型專用（schema 沒有）：PM 依句子與 Ch 2 的時區事實手填。
PROTOTYPE_ONLY = {
    "P04": {"other_tz": {"label": "倫敦", "utc_offset": "+0", "date": "2026-12-08", "start": "10:00", "end": "11:30"},
            "required_equipment": ["video"]},
    "P05": {"other_tz": {"label": "東京", "utc_offset": "+9", "date": "2026-12-04", "start": "11:00", "end": "12:00"},
            "required_equipment": []},
    "P01": {"other_tz": None, "required_equipment": []},
    "P03": {"other_tz": {"label": "紐約", "utc_offset": "-5", "date": "2026-12-03", "start": "21:00", "end": "22:00"},
            "required_equipment": ["video"]},
    "P08": {"other_tz": None, "required_equipment": []},
    "P09": {"other_tz": None, "required_equipment": []},
    "K31": {"other_tz": None, "required_equipment": []},
}


def load_jsonl(p: pathlib.Path) -> dict[str, dict]:
    return {json.loads(l)["id"]: json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()}


def build() -> dict:
    cal = json.loads((LAB / "data" / "calendar.json").read_text(encoding="utf-8"))
    cases = []
    for cid, run, req_file, role in CASES:
        res = load_jsonl(LAB / run / "results.jsonl")[cid]
        req = load_jsonl(LAB / req_file)[cid]
        out = res["output"]
        # v1.0 的後端不知道句子要求了什麼設備（schema 沒有），needs 一律傳空清單
        checks = (grade.hard_checks(out["room"], out["date"], out["start"], out["end"], out.get("attendees"), [])
                  if out.get("action") == "propose" else [])
        cases.append({
            "id": cid,
            "source_run": run,
            "role_in_prototype": role,
            "text": req["text"],
            "model_output": out,
            "model": res["model"],
            "duration_ms": res["duration_ms"],
            "backend_check_v1_0": {"passed": not checks, "failed": checks},
            "prototype_only": PROTOTYPE_ONLY[cid],
        })
    return {
        "_notice": "由 scripts/prototype_fixtures.py 產生，不要手改。model_output 是凍結的功能呼叫輸出原文（配方 F，"
                   "claude-haiku-5-5，prompts/booking_v0.md，2026-12-02）；prototype_only 是 schema 沒有、PM 手填的原型專用資料。",
        "now": cal["now"],
        "now_weekday": cal["now_weekday"],
        "timezone": cal["timezone"],
        "office_hours": cal["office_hours"],
        "rooms": cal["rooms"],
        "equipment_names": cal["equipment_names"],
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
