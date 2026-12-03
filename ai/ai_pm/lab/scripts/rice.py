#!/usr/bin/env python3
"""RICE 計算（Ch 14）：從需求表 CSV 算出 RICE 分數與 MoSCoW 的工作量分配，不手算。

用法（在 lab/ 底下）：
  uv run python scripts/rice.py artifacts/prioritization.csv
  uv run python scripts/rice.py artifacts/prioritization.csv --json

Reach 不寫在 CSV 裡：CSV 只寫分群名稱（reach_segment），每週預約數由本腳本現場跑
sql/rice_reach.sql（data/events.db，合成資料，基準期 13 週）查出來，避免手抄數字。

  RICE = Reach（預約筆數／週）× Impact × Confidence ÷ Effort（人週＝開發＋建評測集）

CSV 欄位（UTF-8、逗號分隔、有表頭）：
  id, requirement, source, reach_segment, reach_reason, impact, impact_reason, confidence, confidence_reason,
  effort_build_pw, effort_eval_pw, moscow, moscow_reason, kano, kano_reason
允許值：impact ∈ {0.25, 0.5, 1, 2, 3}；confidence ∈ {1.0, 0.8, 0.5}；moscow ∈ {Must, Should, Could, Won't}；
kano ∈ {必要, 一維, 魅力, 無差異, 反向}。不合規的列記 FAIL，有任何 FAIL 就 exit 1。

工作量分配：MoSCoW 官方指引（Agile Business Consortium／DSDM）建議 Must 的工作量通常不超過該時間範圍的 60%；
本腳本印出 Must 占「這一版（不含 Won't）」工作量的比例，以及要讓 Must 不超過 60% 時，這一版至少要排多少人週。
"""
import argparse
import csv
import json
import pathlib
import sqlite3
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
IMPACT = {0.25, 0.5, 1.0, 2.0, 3.0}
CONF = {1.0, 0.8, 0.5}
MOSCOW = ["Must", "Should", "Could", "Won't"]
KANO = {"必要", "一維", "魅力", "無差異", "反向"}
MUST_CAP = 0.60


def reach_table(db: pathlib.Path, sql: pathlib.Path) -> dict:
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    rows = con.execute(sql.read_text(encoding="utf-8")).fetchall()
    con.close()
    return {r["segment"]: {"bookings": r["bookings"], "weeks": r["weeks"], "per_week": r["per_week"]} for r in rows}


def num(s: str):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv", type=pathlib.Path)
    ap.add_argument("--db", type=pathlib.Path, default=LAB / "data/events.db")
    ap.add_argument("--sql", type=pathlib.Path, default=LAB / "sql/rice_reach.sql")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    reach = reach_table(a.db, a.sql)
    with a.csv.open(encoding="utf-8", newline="") as f:
        reqs = list(csv.DictReader(f))

    out, fails = [], []
    for r in reqs:
        rid = r.get("id", "?")
        imp, conf = num(r.get("impact")), num(r.get("confidence"))
        eb, ee = num(r.get("effort_build_pw")), num(r.get("effort_eval_pw"))
        seg = r.get("reach_segment", "")
        prob = []
        if seg not in reach:
            prob.append(f"reach_segment「{seg}」不在 rice_reach.sql 的分群裡（{', '.join(reach)}）")
        if imp not in IMPACT:
            prob.append(f"impact {r.get('impact')} 不在 0.25／0.5／1／2／3")
        if conf not in CONF:
            prob.append(f"confidence {r.get('confidence')} 不在 1.0／0.8／0.5")
        if eb is None or ee is None or eb < 0 or ee < 0 or (eb + ee) <= 0:
            prob.append("effort_build_pw、effort_eval_pw 要是非負數，合計大於 0")
        if r.get("moscow") not in MOSCOW:
            prob.append(f"moscow「{r.get('moscow')}」不在 {'／'.join(MOSCOW)}")
        if r.get("kano") not in KANO:
            prob.append(f"kano「{r.get('kano')}」不在 {'／'.join(sorted(KANO))}")
        for col in ("reach_reason", "impact_reason", "confidence_reason", "moscow_reason", "kano_reason"):
            if not (r.get(col) or "").strip():
                prob.append(f"{col} 是空的")
        if prob:
            fails.append((rid, prob))
            continue
        rw = reach[seg]["per_week"]
        effort = eb + ee
        out.append({"id": rid, "requirement": r["requirement"], "moscow": r["moscow"], "kano": r["kano"],
                    "reach_segment": seg, "reach_per_week": rw, "impact": imp, "confidence": conf,
                    "effort_build_pw": eb, "effort_eval_pw": ee, "effort_pw": effort,
                    "rice": round(rw * imp * conf / effort, 1)})

    ranked = sorted(out, key=lambda x: (-x["rice"], x["id"]))
    for i, x in enumerate(ranked, 1):
        x["rank"] = i
    inscope = [x for x in out if x["moscow"] != "Won't"]
    total = sum(x["effort_pw"] for x in inscope)
    by = {m: sum(x["effort_pw"] for x in out if x["moscow"] == m) for m in MOSCOW}
    must = by["Must"]
    must_eval = sum(x["effort_eval_pw"] for x in out if x["moscow"] == "Must")
    summary = {
        "n": len(reqs), "ok": len(out), "fail": len(fails),
        "weeks_in_baseline": next(iter(reach.values()))["weeks"] if reach else None,
        "effort_by_moscow_pw": by,
        "effort_this_release_pw": total,
        "must_share": round(must / total, 3) if total else None,
        "must_eval_share": round(must_eval / must, 3) if must else None,
        "min_release_pw_for_must_le_60pct": round(must / MUST_CAP, 1),
    }

    if a.json:
        print(json.dumps({"reach": reach, "ranked": ranked, "summary": summary,
                          "fails": [{"id": i, "problems": p} for i, p in fails]}, ensure_ascii=False, indent=1))
    else:
        print(f"Reach 分群（sql/rice_reach.sql，基準期 {summary['weeks_in_baseline']} 週，預約筆數／週）：")
        for k, v in reach.items():
            print(f"  {k:<18} {v['bookings']:>5} 筆 → {v['per_week']}／週")
        print()
        print("| 排名 | 需求 | MoSCoW | Kano | Reach 分群 | Reach（筆／週） | Impact | Confidence | Effort（開發＋評測，人週） | RICE |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        for x in ranked:
            print(f"| {x['rank']} | {x['id']} | {x['moscow']} | {x['kano']} | {x['reach_segment']} | {x['reach_per_week']} | "
                  f"{x['impact']:g} | {x['confidence']:.0%} | {x['effort_build_pw']:g}＋{x['effort_eval_pw']:g}＝{x['effort_pw']:g} | {x['rice']} |")
        print()
        print("工作量分配（人週，假設）：" + "、".join(f"{m} {by[m]:g}" for m in MOSCOW))
        print(f"這一版（不含 Won't）合計 {total:g} 人週；Must 占 {summary['must_share']:.1%}"
              f"（DSDM 建議不超過 {MUST_CAP:.0%}）；Must 裡建評測集占 {summary['must_eval_share']:.1%}")
        print(f"要讓 Must 不超過 {MUST_CAP:.0%}，這一版至少要排 {summary['min_release_pw_for_must_le_60pct']:g} 人週")
        for rid, p in fails:
            print(f"[FAIL] {rid}：" + "；".join(p))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
