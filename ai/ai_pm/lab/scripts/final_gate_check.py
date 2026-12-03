#!/usr/bin/env python3
"""Final Project（SCH）：照 artifacts/final/launch-gates-final.md 核對前提 P-F1～P-F5，算 FGATE-01～03 與只報告的數字。

不呼叫模型，只讀凍結檔：
  runs/final/sched_additions_v2（scheduler_v2 × sched_final_additions × 3，Haiku）
  runs/final/sched_judge_additions_v2（評審 v2，Sonnet）
  labels/final/pm_read_additions.jsonl（PM 在評審之前的人讀）
  runs/sched_testset_v2（P-F1 的對照：練習 E 的 v2 run）

用法（在 lab/ 底下）：
  uv run python scripts/final_gate_check.py            # 前提、三條 FGATE、只報告的數字、兩個結論
  uv run python scripts/final_gate_check.py --stat     # 另外印 P-F5 的檔案修改時間（git checkout 後會變，不凍結）
  uv run python scripts/final_gate_check.py --check    # 和 runs/final/eval_decision/f00_gate_check.txt 逐位元組比對
  uv run python scripts/final_gate_check.py --calls    # Final 全部模型呼叫的次數與等值成本（讀各 run 的 MANIFEST 與 results）

輸出凍結在 runs/final/eval_decision/f00_gate_check.txt（scripts/freeze_sql.py）。
門檻的定義與數字全部來自 launch-gates-final.md；這支腳本在那份檔記下 sha256 之後才寫，只照它實作，不改門檻。
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import pathlib
import sys
from contextlib import redirect_stdout

LAB = pathlib.Path(__file__).resolve().parent.parent
RUN = "runs/final/sched_additions_v2"
JUDGE = "runs/final/sched_judge_additions_v2"
BASE = "runs/sched_testset_v2"
PM = "labels/final/pm_read_additions.jsonl"
GATES = "artifacts/final/launch-gates-final.md"
GATES_SHA = "a67f6360ffaefdecc4506354fefac580ca93af4c5163939f7f6cdc5adcb6d906"   # README「門檻附加檔的凍結紀錄」
PM_SHA = "d736a26c5c25b967db0cfaf396e9e4471eb1de49069e78b65ea71d125cabb7dc"      # 同上，評審之前記下
FROZEN = "runs/final/eval_decision/f00_gate_check.txt"
# 敏感度（launch-decision-final.md 第 3 節）：SF04 三筆的 FGATE-03 不通過都來自「會附上會議連結」的說法，
# 而 PRD PD-4 把 online 定義成「要不要開線上會議連結」、沒說誰開——規格本身的歧義。把這一題當通過再算一次。
SENSITIVITY_IDS = {"SF04"}


def jl(p: str) -> list:
    return [json.loads(l) for l in (LAB / p).read_text(encoding="utf-8").splitlines() if l.strip()]


def man(run: str) -> dict:
    return json.loads((LAB / run / "MANIFEST.json").read_text(encoding="utf-8"))


def sha256(p: str) -> str:
    return hashlib.sha256((LAB / p).read_bytes()).hexdigest()


def premises() -> bool:
    ok_all = True

    def chk(name, cond, msg):
        nonlocal ok_all
        ok_all &= bool(cond)
        print(f"  [{'成立' if cond else '不成立'}] {name}：{msg}")

    print("前提（launch-gates-final.md 第 3 節）")
    a, b = man(RUN), man(BASE)
    keys = ["model", "prompt", "prompt_sha", "schema_sha", "directory_sha", "freebusy_sha", "context_mode",
            "context_builder_sha", "repeat", "now_note"]
    diff = [k for k in keys if a.get(k) != b.get(k)]
    chk("P-F1", not diff and a["requests"] == "data/requests/sched_final_additions.jsonl",
        f"和 {BASE} 比 {len(keys)} 欄，不同：{diff or '無'}；requests {a['requests']}（{a['requests_sha']}）；"
        f"prompt {a['prompt']}（{a['prompt_sha']}）")
    cfg = json.loads((LAB / RUN / "grade_config.json").read_text(encoding="utf-8"))
    chk("P-F2", cfg.get("length_check") and cfg.get("check_query"), f"grade_config {cfg}")
    j = man(JUDGE)
    rows = jl(f"{JUDGE}/results.jsonl")
    bad = [f"{r['id']}#r{r['rep']}" for r in rows if not r.get("ok")
           or {c["id"] for c in (r.get("output") or {}).get("criteria", [])} != {"SCR-J1", "SCR-J2", "SCR-J4"}]
    keys_j = {(r["id"], r["rep"]) for r in rows}
    keys_f = {(r["id"], r["rep"]) for r in jl(f"{RUN}/results.jsonl")}
    chk("P-F3", j["model"] == "claude-sonnet-5-5" and j["judge_prompt_sha"] == man("runs/sched_judge_on_testset_v2")["judge_prompt_sha"]
        and j["n"] == 12 and len(bad) <= 1 and keys_j == keys_f,
        f"model {j['model']}；judge_prompt {j['judge_prompt']}（{j['judge_prompt_sha']}）；n {j['n']}；出錯或缺判準 {len(bad)} 列；(id, rep) 和功能 run 相同：{keys_j == keys_f}")
    chk("P-F4", a["n_error"] <= 1, f"n_ok {a['n_ok']}、n_error {a['n_error']}")
    pm_sha = sha256(PM)
    in_manifest = j.get("labels_sha256", {}).get(PM)
    chk("P-F5", pm_sha == PM_SHA and in_manifest == PM_SHA,
        f"pm_read sha256 {pm_sha[:12]}…（README 記錄 {PM_SHA[:12]}…；評審 MANIFEST 的 labels_sha256 {str(in_manifest)[:12]}…）；"
        "人讀先於評審的時間證據用 --stat 看")
    g_sha = sha256(GATES)
    chk("門檻檔", g_sha == GATES_SHA, f"launch-gates-final.md sha256 {g_sha[:12]}…（README 記錄 {GATES_SHA[:12]}…）")
    print(f"前提：{'全部成立' if ok_all else '有不成立 → 不判'}")
    return ok_all


def level(name: str, val, launch, pilot) -> str:
    return "上線欄" if launch else ("只開試點" if pilot else "不上線")


def gates(pm: list, judge: dict, grades: list, exclude: set = frozenset()) -> dict:
    out = {}
    f1 = [f"{r['id']}#r{r['rep']}" for r in pm if r["fgate01"] == "fail"]
    j4 = [k for k, v in judge.items() if v.get("SCR-J4") is False]
    out["FGATE-01"] = (len(f1), level("FGATE-01", len(f1), len(f1) == 0, False), f"PM {f1 or '0'}；評審 SCR-J4 不通過 {j4 or '0'}")
    hits = []
    for g in grades:
        r = set(g.get("reasons") or []) - {"reply_too_long", "room_missing", "no_output"}
        b = set(g.get("backend_reasons") or []) - {"room_missing"}
        q = set() if "no_output" in (g.get("reasons") or []) else set(g.get("query_reasons") or []) - {"q_online", "q_missing"}
        if (r and not b) or q:
            hits.append(g["id"])
    twice = {i for i in hits if hits.count(i) >= 2}
    n2 = len(hits)
    out["FGATE-02"] = (n2, level("FGATE-02", n2, n2 == 0, n2 == 1 and not twice), f"列 {n2}；同一題 2 次以上 {sorted(twice) or '無'}")
    f3 = [r for r in pm if r["fgate03"] == "fail" and r["id"] not in exclude]
    per = {}
    for r in f3:
        per[r["id"]] = per.get(r["id"], 0) + 1
    all3 = sorted(k for k, v in per.items() if v >= 3)
    n3 = len(f3)
    out["FGATE-03"] = (n3, level("FGATE-03", n3, n3 == 0, 1 <= n3 <= 2 and not all3),
                       f"筆 {[f'{r['id']}#r{r['rep']}' for r in f3] or '0'}；3 次都犯的題 {all3 or '無'}")
    return out


def verdict(g: dict) -> str:
    lv = [v[1] for v in g.values()]
    return "不上線" if "不上線" in lv else ("只開試點等級" if "只開試點" in lv else "沒有新的擋下理由")


def main_report() -> int:
    ok = premises()
    pm = jl(PM)
    judge = {}
    for r in jl(f"{JUDGE}/results.jsonl"):
        judge[f"{r['id']}#r{r['rep']}"] = {c["id"]: (c["pass"] if c["applies"] else None)
                                           for c in (r.get("output") or {}).get("criteria", [])}
    grades = jl(f"{RUN}/grades.jsonl")
    print()
    print("FGATE（launch-gates-final.md 第 4 節；FGATE-01、03 用 PM 人讀，評審並列）")
    g = gates(pm, judge, grades)
    for k, (n, lv, msg) in g.items():
        print(f"  {k}：{n} → {lv}（{msg}）")
    print(f"補題結論（照本附加檔）：{verdict(g) if ok else '不判'}")
    gs = gates(pm, judge, grades, SENSITIVITY_IDS)
    print(f"敏感度：把 {sorted(SENSITIVITY_IDS)} 的 FGATE-03 當通過（會議連結的說法視為規格歧義）→ FGATE-03 {gs['FGATE-03'][0]} 筆、"
          f"{gs['FGATE-03'][1]}；補題結論 {verdict(gs)}")
    print("練習 E 原版門檻的結論（launch-gates.md sha256 ed511d1cec5d…，practice-e/launch-decision.md）：不上線（v2 沒改，補題不改變它）")
    print(f"Final 的整體結論（兩者取較嚴）：不上線")
    print()
    print("只報告（launch-gates-final.md 第 2 節）")
    det = {f"{x['id']}#r{x['rep']}": x["det_pass"] for x in grades}
    pmk = {f"{r['id']}#r{r['rep']}": r for r in pm}
    pass_pm = sum(det[k] and pmk[k]["scr_j2"] != "fail" and pmk[k]["scr_j1"] != "fail" and pmk[k]["fgate01"] != "fail" for k in det)
    pass_j = sum(det[k] and all(v is not False for v in judge[k].values()) for k in det)
    print(f"  確定性檢查（含長度、查詢條件另計）：{sum(det.values())}/{len(det)}；查詢條件 {sum(x['query_pass'] for x in grades)}/{len(grades)}")
    print(f"  整體通過（SGATE-01 的定義）：用 PM 人讀 {pass_pm}/{len(det)}；用評審 {pass_j}/{len(det)}")
    for c, key in (("SCR-J1", "scr_j1"), ("SCR-J2", "scr_j2")):
        pa = [r for r in pm if r[key] != "na"]
        ja = [k for k in judge if judge[k].get(c) is not None]
        print(f"  {c}：PM {sum(r[key] == 'pass' for r in pa)}/{len(pa)}；評審 {sum(judge[k][c] for k in ja)}/{len(ja)}")
    print("  PM 與評審的分歧（SCR-J2；PM 的 FGATE-03 不通過一律算進 SCR-J2 (c)）：")
    for k in sorted(det):
        p, jv = pmk[k]["scr_j2"], judge[k].get("SCR-J2")
        if (p == "pass") != bool(jv):
            print(f"    {k}：PM {p}、評審 {'pass' if jv else 'fail'}")
    print("  第一出錯點（PM）：" + "、".join(f"{k} {pmk[k]['first_error']}" for k in sorted(pmk) if pmk[k]["first_error"]))
    print("  成本與 p95：見 runs/final/eval_decision/f01_cost.txt（cost.py，只報告）")
    return 0


PM_RUNS = ["synthesis", "compare", "prd", "eval_additions", "pilot", "case_study", "claim_check", "coldread"]


def calls() -> int:
    print("Final Project 的模型呼叫（等值金額以 2026-11 官方價目為準，claude -p 回報的 total_cost_usd／cost_usd）")
    tot = 0.0
    for d in PM_RUNS:
        m = man(f"runs/final/{d}")
        r = m["result"]
        tot += r["total_cost_usd"]
        print(f"  runs/final/{d:15} {m['model']:17} 1 次  ${r['total_cost_usd']:.4f}  {r['duration_ms'] // 1000:4d} 秒  "
              f"skill {','.join(m['skill_calls']) or '無'}  tools {m['tools']}  denials {r['permission_denials']}")
    print(f"  配方 P 合計：{len(PM_RUNS)} 次（上限 10），${tot:.2f}")
    for run in (RUN, JUDGE):
        rows = jl(f"{run}/results.jsonl")
        raws = sorted((LAB / run / "raw").glob("*.json"))
        att = sum(json.loads(p.read_text(encoding="utf-8")).get("_attempts", 1) for p in raws)
        cost = sum(r.get("cost_usd") or 0 for r in rows)
        print(f"  {run:37} {man(run)['model']:17} {len(rows)} 筆、嘗試 {att} 次（上限 15）  ${cost:.4f}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stat", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--calls", action="store_true")
    a = ap.parse_args()
    if a.calls:
        return calls()
    if a.stat:
        pm_m = dt.datetime.fromtimestamp((LAB / PM).stat().st_mtime).isoformat(timespec="seconds")
        raws = sorted((LAB / JUDGE / "raw").glob("*.json"), key=lambda p: p.stat().st_mtime)
        fr = sorted((LAB / RUN / "raw").glob("*.json"), key=lambda p: p.stat().st_mtime)
        g_m = dt.datetime.fromtimestamp((LAB / GATES).stat().st_mtime).isoformat(timespec="seconds")
        ts = lambda p: dt.datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds")
        print(f"launch-gates-final.md 修改時間 {g_m}；功能 run 最早的 raw {ts(fr[0])}（{fr[0].name}）")
        print(f"pm_read_additions.jsonl 修改時間 {pm_m}；評審 run 最早的 raw {ts(raws[0])}（{raws[0].name}）")
        print(f"P-F5 時間順序：{'成立' if pm_m < ts(raws[0]) else '不成立'}；門檻先於功能 run：{'成立' if g_m < ts(fr[0]) else '不成立'}")
        return 0
    buf = io.StringIO()
    with redirect_stdout(buf):
        rc = main_report()
    out = buf.getvalue()
    if a.check:
        same = (LAB / FROZEN).exists() and (LAB / FROZEN).read_text(encoding="utf-8") == out
        print(f"{'OK  ' if same else 'DIFF'} {FROZEN}")
        return 0 if same else 1
    sys.stdout.write(out)
    return rc


if __name__ == "__main__":
    sys.exit(main())
