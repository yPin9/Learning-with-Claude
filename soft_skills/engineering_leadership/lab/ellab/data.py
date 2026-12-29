"""讀 lab/data/。欄位型別在這裡轉好，各章不要自己再解析一次。"""
import csv
import json
import os
from datetime import datetime
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("ELLAB_DATA", LAB / "data"))
TEAMS = ["派車隊", "司機隊", "溫控隊", "帳務隊", "平台隊"]
# 三個時點：接手派車隊、升任工程總監、接任 CTO
T1, T2, T3 = datetime(2026, 1, 5), datetime(2026, 7, 1), datetime(2027, 1, 4)
AI_DAY, REVIEW_DAY, GOAL_DAY = datetime(2026, 5, 18), datetime(2026, 2, 2), datetime(2026, 7, 1)

_INT = {"lines", "failed", "changes", "planned", "score", "proposed", "final", "employed", "severity", "detected_min", "mitigated_min", "commander_is_fixer", "exec_in_channel",
        "customers", "asked_engineers_first", "eng_p50_days", "eng_p90_days", "promised_days", "actual_days", "happened", "monthly_salary", "leave_days_2026h1", "recovery_min",
        "band_low", "band_mid", "band_high"} | {f"q{i}" for i in range(1, 9)}
_FLOAT = {"ai_share", "est_days", "blocked_days", "probability"}
_DATE = {"first_commit", "opened", "first_review", "merged", "deployed", "created", "started", "finished", "hired", "left", "start", "end", "made", "resolve_by", "applied", "phone", "homework", "onsite", "offer", "effective"}


def rows(name):
    """讀 data/<name>.csv；空字串變成 None。零列視為錯誤，避免「沒讀到資料」被當成「沒有問題」。"""
    out = []
    with open(DATA / f"{name}.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            for k, v in r.items():
                if v == "":
                    r[k] = None if k in _INT | _FLOAT | _DATE else v
                elif k in _INT:
                    r[k] = int(v)
                elif k in _FLOAT:
                    r[k] = float(v)
                elif k in _DATE:
                    r[k] = datetime.fromisoformat(v)
            out.append(r)
    if not out:
        raise ValueError(f"{name}.csv 沒有任何一列")
    return out


def finance():
    return json.loads((DATA / "finance.json").read_text(encoding="utf-8"))


def people(on=None, team=None, ic=None):
    """on＝那一天在職的人；ic=True 只要非主管。"""
    out = []
    for p in rows("people"):
        if on and not (p["hired"] <= on and (p["left"] is None or on <= p["left"])):
            continue
        if team and p["team"] != team:
            continue
        if ic is not None and (p["level"][0] == "E") != ic:
            continue
        out.append(p)
    return out


def between(items, field, start, end):
    """start ≤ 日期 < end；欄位是 None 的列不算。"""
    return [x for x in items if x[field] is not None and start <= x[field] < end]


def hours(a, b):
    return (b - a).total_seconds() / 3600
