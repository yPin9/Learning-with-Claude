#!/usr/bin/env python3
"""AI 排會建議（SCH）：用 claude -p（配方 F）批次呼叫功能 prompt，把結果凍結到 runs/。

和 run_feature.py 用同一組旗標與呼叫方式（FLAGS、call、sha、summarize 直接 import），差別只在情境：
現在時間＋使用者是誰＋名錄（姓名、別名、辦公室、時區、當地工作時間）＋會議室規格＋
涵蓋期間內每個人的忙碌區段與會議室的預約（全部換成台北時間，只有起訖，沒有標題與與會者）。

用法（在 lab/ 底下）：
  uv run python scripts/run_scheduler.py --prompt prompts/scheduler_v0.md \
      --requests data/requests/sched_poc_10.jsonl --out runs/sched_poc_v0 [--model claude-haiku-5-5] [--jobs 5]
  uv run python scripts/run_scheduler.py ... --dry-run        # 印出第一筆會跑的指令
  uv run python scripts/run_scheduler.py ... --show-context   # 印出附在使用者訊息前面的完整情境
  --note '{"also_serves_as": "runs/sched_cost_haiku"}'      # 額外寫進 MANIFEST.json 的欄位

--context-mode（練習 C 新增；預設 freebusy＝上面描述的 v0 情境，舊的 run 照原樣重現）：
  freebusy    全部名錄＋每個人與每間房的忙碌區段（scheduler_v0，練習 B 的 PoC）
  candidates  後端先算好的可行區段（scripts/sched_candidates.py）：只列句子提到的名錄條目（不含工作時間）、
              每個與會者組合在範圍內的可行區段、區段的各地當地時間與可用會議室；不送任何人的忙碌區段。
              情境依每一句話各自產生（名字比對要看句子），MANIFEST 記情境字數的範圍。scheduler_v1 搭配它與
              schema/scheduler_v1.schema.json：
  uv run python scripts/run_scheduler.py --prompt prompts/scheduler_v1.md --schema schema/scheduler_v1.schema.json \
      --context-mode candidates --requests data/requests/sched_analysis_40.jsonl --out runs/sched_analysis_v1

已經存在的輸出不會重跑（凍結原則）；要重跑請換一個 --out 目錄。
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import pathlib
import subprocess
import sys

from run_feature import FLAGS, LAB, build_cmd, call, sha, summarize
import sched_candidates

WEEKDAYS = "一二三四五六日"
EQUIP = {"screen": "螢幕", "video": "視訊設備", "whiteboard": "白板"}


def fmt_day(iso_date: str) -> str:
    d = dt.date.fromisoformat(iso_date)
    return f"{d.month:02d}/{d.day:02d}（{WEEKDAYS[d.weekday()]}）"


def render_blocks(blocks: list) -> list:
    """同一天的區段放一行；跨台北午夜的區段寫成「23:30–次日 00:30」。"""
    by_day = {}
    for b in blocks:
        sd, st = b["start"].split("T")
        ed, et = b["end"].split("T")
        by_day.setdefault(sd, []).append(f"{st}–{'次日 ' if ed != sd else ''}{et}")
    return [f"{fmt_day(d)} " + "、".join(v) for d, v in sorted(by_day.items())]


SCH_NOW_NOTE = "（這是排會系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次排會無關。）"


def render_context(dr: dict, fb: dict, now_note: bool = False) -> str:
    people = {p["person_id"]: p for p in dr["people"]}
    me = people[dr["requester"]]
    lines = [f"現在時間：{dr['now'].replace('T', ' ')}（{dr['now_weekday']}），{dr['timezone']}。"]
    if now_note:
        lines.append(SCH_NOW_NOTE)
    lines += [f"使用者：{me['name']}（{me['person_id']}），{me['office']}辦公室。",
             "",
             "名錄（person_id｜姓名｜別名｜辦公室｜時區｜當地工作時間，週一到週五）："]
    for p in dr["people"]:
        lines.append(f"- {p['person_id']}｜{p['name']}｜{'、'.join(p['aliases'])}｜{p['office']}｜{p['timezone']}｜"
                     f"{p['work_hours'][0]}–{p['work_hours'][1]}")
    lines += ["", f"台北辦公室的會議室（可預約時間 {dr['room_hours'][0]}–{dr['room_hours'][1]}，台北時間）："]
    for r, spec in dr["rooms"].items():
        eq = "、".join(EQUIP[e] for e in spec["equipment"]) or "無設備"
        lines.append(f"- {r}：{spec['capacity']} 人，{eq}")
    lines += ["", f"忙碌區段（{fb['coverage'][0]}～{fb['coverage'][1]}，以下全部是台北時間，只有起訖；沒列出的時間是空的）："]
    for pid, blocks in fb["people"].items():
        lines.append(f"[{pid}]")
        lines += [f"  {x}" for x in render_blocks(blocks)] or ["  （無）"]
    lines += ["", "會議室已被預約的時段（台北時間）："]
    for r, blocks in fb["rooms"].items():
        lines.append(f"[{r}]")
        lines += [f"  {x}" for x in render_blocks(blocks)] or ["  （無）"]
    return "\n".join(lines) + "\n\n使用者："


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--requests", required=True)
    ap.add_argument("--out")
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--schema", default="schema/scheduler.schema.json")
    ap.add_argument("--directory", default="data/scheduler/directory.json")
    ap.add_argument("--freebusy", default="data/scheduler/freebusy.json")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=5)
    ap.add_argument("--ids", default="", help="逗號分隔，只跑這些 id")
    ap.add_argument("--note", default="", help="JSON 物件，額外寫進 MANIFEST.json")
    ap.add_argument("--now-note", choices=["on", "off"], default="on",
                    help="情境加一句「以情境時間為準」（claude -p 會注入執行當天的日期，見 run_feature.py 檔頭）")
    ap.add_argument("--context-mode", choices=["freebusy", "candidates"], default="freebusy",
                    help="freebusy：全部忙碌區段（v0）；candidates：後端算好的可行區段（v1，練習 C）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--show-context", action="store_true")
    a = ap.parse_args()

    prompt_p, schema_p, dir_p, fb_p, req_p = (LAB / a.prompt, LAB / a.schema, LAB / a.directory, LAB / a.freebusy, LAB / a.requests)
    system_prompt, schema = prompt_p.read_text(encoding="utf-8"), schema_p.read_text(encoding="utf-8")
    nn = a.now_note == "on"
    reqs = [json.loads(l) for l in req_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.ids:
        keep = set(a.ids.split(","))
        reqs = [r for r in reqs if r["id"] in keep]
    if a.context_mode == "candidates":
        dr = sched_candidates.load(a.directory, a.freebusy)
        # 只用 id 與 text 組情境；gold 不進情境
        ctxs = {r["id"]: sched_candidates.render_context(r["text"], dr, now_note=nn) for r in reqs}
    else:
        one = render_context(json.loads(dir_p.read_text(encoding="utf-8")), json.loads(fb_p.read_text(encoding="utf-8")), now_note=nn)
        ctxs = {r["id"]: one for r in reqs}
    ctx = ctxs[reqs[0]["id"]]

    if a.show_context:
        print(ctx + reqs[0]["text"])
        return 0
    if a.dry_run:
        cmd = build_cmd(a.model, f"$(cat {a.prompt})", f"$(cat {a.schema})", "<情境>" + reqs[0]["text"])
        print(" \\\n  ".join(repr(x) if " " in x or "\n" in x else x for x in cmd))
        print(f"（<情境> 共 {len(ctx)} 字，用 --show-context 看全文）", file=sys.stderr)
        return 0
    if not a.out:
        ap.error("需要 --out")

    out = LAB / a.out
    (out / "raw").mkdir(parents=True, exist_ok=True)
    jobs = []
    for r in reqs:
        for k in range(1, a.repeat + 1):
            raw = out / "raw" / f"{r['id']}__r{k}.json"
            if not raw.exists():
                jobs.append((r, k, raw))
    print(f"{len(jobs)} calls to make ({len(reqs)} requests × {a.repeat} repeats, existing outputs kept)", file=sys.stderr)

    def work(job):
        r, k, raw = job
        d = call(build_cmd(a.model, system_prompt, schema, ctxs[r["id"]] + r["text"]))
        raw.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        return r["id"], k

    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for i, (rid, k) in enumerate(ex.map(work, jobs), 1):
            if i % 5 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)} done (last {rid} r{k})", file=sys.stderr)

    rows = []
    for r in reqs:
        for k in range(1, a.repeat + 1):
            d = json.loads((out / "raw" / f"{r['id']}__r{k}.json").read_text(encoding="utf-8"))
            rows.append(summarize(r["id"], k, d, a.model))
    (out / "results.jsonl").write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows), encoding="utf-8")

    cli = subprocess.run(["claude", "--version"], capture_output=True, text=True).stdout.strip()
    manifest = {
        "run": a.out, "created": dt.date.today().isoformat(), "model": a.model, "claude_cli": cli,
        "prompt": a.prompt, "prompt_sha": sha(prompt_p), "schema": a.schema, "schema_sha": sha(schema_p),
        "directory": a.directory, "directory_sha": sha(dir_p), "freebusy": a.freebusy, "freebusy_sha": sha(fb_p),
        "requests": a.requests, "requests_sha": sha(req_p), "n_requests": len(reqs), "repeat": a.repeat,
        "n_ok": sum(x["ok"] for x in rows), "n_error": sum(not x["ok"] for x in rows),
        "context_chars": len(ctx), "now_note": nn, "cli_injected_date": dt.date.today().isoformat(), "flags": FLAGS,
    }
    if a.context_mode == "candidates":
        lens = sorted(len(c) for c in ctxs.values())
        manifest.update({"context_mode": "candidates", "context_chars": {"min": lens[0], "max": lens[-1],
                         "mean": round(sum(lens) / len(lens), 1)},
                         "context_builder": "scripts/sched_candidates.py",
                         "context_builder_sha": sha(LAB / "scripts" / "sched_candidates.py"),
                         "attempts_total": sum(x.get("attempts") or 1 for x in rows)})
    if a.note:
        manifest.update(json.loads(a.note))
    (out / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("run", "model", "n_requests", "repeat", "n_ok", "n_error")}, ensure_ascii=False))
    return 0 if manifest["n_error"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
