#!/usr/bin/env python3
"""AI 評審：用 claude -p（配方 F，預設 claude-sonnet-5-5）逐筆判功能輸出是否符合需要判斷的判準。

評審看得到：情境（現在時間、已存在預約）、使用者那句話、功能的輸出 JSON。
評審看不到：gold。上線後的真實流量沒有 gold，評審要能在沒有標準答案的情況下判斷。

用法（在 lab/ 底下）：
  uv run python scripts/judge.py --run runs/calib_pool --requests data/requests/calib_pool.jsonl \
      --judge-prompt prompts/judge_v1.md --criteria CR-J1,CR-J3,CR-J5 --out runs/judge_v1_on_calib
已存在的判決不會重跑（凍結原則）。

AI 排會建議（SCH，練習 E，2026-12-03 追加）：被評的 run 的 MANIFEST 是 context_mode "candidates" 時，
評審看到的情境改成和功能當時一樣的「後端算好的可行區段」：每一句話各自由 scripts/sched_candidates.py
依 MANIFEST 記的名錄與 free/busy 重組（一律加 NOW_NOTE），MANIFEST 另記 context_builder 與 sha。
NLB 的 run（bookings、free_slots）走原本的路徑，行為不變。
  uv run python scripts/judge.py --run runs/sched_analysis_v1 --requests data/requests/sched_analysis_40.jsonl \
      --judge-prompt prompts/sched_judge_v1.md --criteria SCR-J1,SCR-J2,SCR-J4 --out runs/sched_judge_v1_on_analysis --ids ...
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from run_feature import FLAGS, LAB, render_context, render_free_slots, sha, call  # noqa: E402


def schema_for(criteria: list) -> str:
    item = {"type": "object", "additionalProperties": False, "required": ["id", "applies", "pass", "reason"],
            "properties": {"id": {"type": "string", "enum": criteria}, "applies": {"type": "boolean"},
                           "pass": {"type": "boolean"}, "reason": {"type": "string"}}}
    return json.dumps({"type": "object", "additionalProperties": False, "required": ["criteria"],
                       "properties": {"criteria": {"type": "array", "items": item}}}, ensure_ascii=False)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--requests", required=True)
    ap.add_argument("--judge-prompt", required=True)
    ap.add_argument("--criteria", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="claude-sonnet-5-5")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--ids", default="")
    ap.add_argument("--labels", default="", help="逗號分隔；這次校準對照的標註與切分檔，sha256 記進 MANIFEST 的 labels_sha256（只記錄，不影響判決）")
    ap.add_argument("--purpose", default="", help="這個 run 的用途，記進 MANIFEST 的 purpose（只記錄）")
    ap.add_argument("--dry-run", action="store_true", help="印出第一筆要送給評審的使用者訊息與會呼叫幾次，不呼叫模型")
    a = ap.parse_args()

    crits = a.criteria.split(",")
    schema = schema_for(crits)
    jp = LAB / a.judge_prompt
    system_prompt = jp.read_text(encoding="utf-8")
    man = json.loads((LAB / a.run / "MANIFEST.json").read_text(encoding="utf-8"))
    reqs = {r["id"]: r for r in (json.loads(l) for l in (LAB / a.requests).read_text(encoding="utf-8").splitlines() if l.strip())}
    sch = man.get("context_mode") == "candidates"
    if sch:  # SCH：每一句話各自的可行區段情境（和功能當時看到的一樣；gold 不進情境）
        import sched_candidates
        dr = sched_candidates.load(man["directory"], man["freebusy"])
        ctxs = {i: sched_candidates.render_context(r["text"], dr, now_note=True) for i, r in reqs.items()}
    else:
        cal = json.loads((LAB / man.get("calendar", "data/calendar.json")).read_text(encoding="utf-8"))
        # 評審看到的情境和功能當時看到的一樣（bookings 或 free_slots）
        # 評審在別天執行時也會被 claude -p 注入當天日期，所以評審的情境一律加 NOW_NOTE（見 run_feature.py 檔頭）
        ctx = render_free_slots(cal, now_note=True) if man.get("context_mode") == "free_slots" else render_context(cal, now_note=True)
        ctxs = {i: ctx for i in reqs}
    rows = [json.loads(l) for l in (LAB / a.run / "results.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.ids:
        keep = set(a.ids.split(","))
        rows = [r for r in rows if r["id"] in keep]
    out = LAB / a.out

    def message(r):
        return (ctxs[r["id"]] + reqs[r["id"]]["text"] + "\n\n功能的輸出（JSON）：\n" +
                json.dumps(r["output"], ensure_ascii=False, indent=1) +
                f"\n\n請逐條判斷這些判準：{', '.join(crits)}。")

    jobs = [r for r in rows if not (out / "raw" / f"{r['id']}__r{r['rep']}.json").exists()]
    print(f"{len(jobs)} judge calls to make", file=sys.stderr)
    if a.dry_run:
        if jobs:
            print(message(jobs[0]))
        print(f"（dry run：{len(jobs)} 次呼叫、system prompt {len(system_prompt)} 字、schema {schema}）", file=sys.stderr)
        return 0
    (out / "raw").mkdir(parents=True, exist_ok=True)

    def work(r):
        cmd = ["claude", "-p", message(r), "--model", a.model, "--system-prompt", system_prompt, "--json-schema", schema, *FLAGS]
        d = call(cmd)
        (out / "raw" / f"{r['id']}__r{r['rep']}.json").write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        return r["id"]

    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for i, rid in enumerate(ex.map(work, jobs), 1):
            if i % 10 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)} done (last {rid})", file=sys.stderr)

    res = []
    for r in rows:
        d = json.loads((out / "raw" / f"{r['id']}__r{r['rep']}.json").read_text(encoding="utf-8"))
        res.append({"id": r["id"], "rep": r["rep"], "ok": not d.get("is_error", False), "output": d.get("structured_output"),
                    "cost_usd": (d.get("total_cost_usd") or 0) + (d.get("_failed_cost_usd") or 0), "duration_ms": d.get("duration_ms"), "model": a.model})
    (out / "results.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in res), encoding="utf-8")
    cli = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    manifest = {"run": a.out, "judged_run": a.run, "created": dt.date.today().isoformat(), "model": a.model,
                "claude_cli": cli, "judge_prompt": a.judge_prompt, "judge_prompt_sha": sha(jp), "criteria": crits,
                "n": len(res), "n_ok": sum(x["ok"] for x in res), "n_error": sum(not x["ok"] for x in res)}
    manifest["now_note"] = True  # 評審情境一律加 NOW_NOTE（Ch 0、lab/README.md：claude -p 會注入執行當天日期）
    manifest["cli_injected_date"] = dt.date.today().isoformat()
    if a.labels:  # 2026-12-03 追加：證明評審跑的時候標註與切分是哪一版（先標註、後評審）
        manifest["labels_sha256"] = {p: hashlib.sha256((LAB / p).read_bytes()).hexdigest() for p in a.labels.split(",")}
    if a.purpose:
        manifest["purpose"] = a.purpose
    if sch:
        manifest.update({"context_mode": "candidates", "context_builder": "scripts/sched_candidates.py",
                         "context_builder_sha": sha(LAB / "scripts" / "sched_candidates.py"),
                         "directory": man["directory"], "freebusy": man["freebusy"],
                         "requests": a.requests, "requests_sha": sha(LAB / a.requests)})
    (out / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("run", "model", "n", "n_ok", "n_error")}, ensure_ascii=False))
    return 0 if manifest["n_error"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
