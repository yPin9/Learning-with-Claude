#!/usr/bin/env python3
"""一句話訂會議室：用 claude -p（配方 F）批次呼叫功能 prompt，把結果凍結到 runs/。

用法（在 lab/ 底下）：
  uv run python scripts/run_feature.py --prompt prompts/booking_v1.md \
      --requests data/requests/analysis_100.jsonl --out runs/analysis_v1 [--repeat 1] [--jobs 6]
  uv run python scripts/run_feature.py ... --dry-run   # 只印出第一筆會跑的指令

已經存在的輸出不會重跑（凍結原則）；要重跑請換一個 --out 目錄。

注意：claude -p 即使用了 --system-prompt 與配方 F 的旗標，仍會在系統訊息裡加一句
「Today's date is <你執行當天的日期>.」（2026-12-03 實測，runs/datecheck_v1_1203）。情境的「現在」
固定是 2026-12-02，所以在別天執行時模型會看到兩個「今天」。--now-note on（預設）會在情境第一行
後面加一句 NOW_NOTE，說明以情境的時間為準；2026-12-02 當天跑的 run（analysis_v1 等）沒有這句，
MANIFEST 的 now_note 欄位記錄了每個 run 用的是哪一種。正式產品直接呼叫 Messages API，沒有這個注入。
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import hashlib
import json
import pathlib
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
FLAGS = ["--output-format", "json", "--tools", "", "--disable-slash-commands",
         "--strict-mcp-config", "--setting-sources", "", "--no-chrome", "--no-session-persistence"]


NOW_NOTE = "（這是預約系統的時鐘。判斷今天、明天、下週一律以這個時間為準；系統訊息裡的其他日期和這次預約無關。）"


def render_context(cal: dict, now_note: bool = False) -> str:
    """把 calendar.json 變成附在使用者訊息前面的情境（每次呼叫都一樣）。"""
    lines = [f"現在時間：{cal['now'].replace('T', ' ')}（{cal['now_weekday']}），{cal['timezone']}。"]
    if now_note:
        lines.append(NOW_NOTE)
    lines.append("已存在的預約：")
    for b in cal["bookings"]:
        lines.append(f"- {b['date']} {b['room']} {b['start']}–{b['end']}（{b['by']}）")
    return "\n".join(lines) + "\n使用者："


WEEKDAYS = "一二三四五六日"


def render_free_slots(cal: dict, days: int | None = None, now_note: bool = False) -> str:
    """v2 的情境：後端先算好每間房每天的空檔（台北時間），不送預約人是誰。

    days 省略時列到行事曆裡最後一筆預約的那一天，最後再加一行說明之後的日期沒有任何預約。
    （2026-12-03 修正：原本固定列 17 天＝12/02–12/18，calendar_dense.json 的預約一直到 12/30，
    12/19 以後的預約與空檔都沒送進情境，而情境又寫「沒列出的時段都不能訂」。修正前沒有任何
    free_slots 的 run。）
    """
    def m(s):
        h, mm = s.split(":"); return int(h) * 60 + int(mm)
    def f(x):
        return f"{x // 60:02d}:{x % 60:02d}"
    now_d, now_t = cal["now"].split("T")
    open_, close = (m(x) for x in cal["office_hours"])
    d0 = dt.date.fromisoformat(now_d)
    if days is None:
        last = max([dt.date.fromisoformat(b["date"]) for b in cal["bookings"]] + [d0])
        days = (last - d0).days + 1
    lines = [f"現在時間：{cal['now'].replace('T', ' ')}（{cal['now_weekday']}），{cal['timezone']}。"]
    if now_note:
        lines.append(NOW_NOTE)
    lines += ["以下是後端算好的可預約空檔（台北時間，已扣掉現有預約與已經過去的時間；沒列出的時段都不能訂）："]
    for k in range(days):
        day = d0 + dt.timedelta(days=k)
        ds = day.isoformat()
        parts = []
        for room in cal["rooms"]:
            busy = sorted((m(b["start"]), m(b["end"])) for b in cal["bookings"] if b["date"] == ds and b["room"] == room)
            start = max(open_, m(now_t)) if ds == now_d else open_
            free, cur = [], start
            for s, e in busy:
                if s > cur:
                    free.append((cur, min(s, close)))
                cur = max(cur, e)
            if cur < close:
                free.append((cur, close))
            free = [(s, e) for s, e in free if e - s >= 15]
            parts.append(f"{room} " + ("、".join(f"{f(s)}–{f(e)}" for s, e in free) if free else "無空檔"))
        lines.append(f"- {ds}（{WEEKDAYS[day.weekday()]}）" + "；".join(parts))
    after = d0 + dt.timedelta(days=days)
    lines.append(f"- {after.isoformat()}（{WEEKDAYS[after.weekday()]}）以後：所有會議室都沒有任何預約，"
                 f"每天 {f(open_)}–{f(close)} 都可訂")
    return "\n".join(lines) + "\n使用者："


def sha(path: pathlib.Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


def build_cmd(model: str, system_prompt: str, schema: str, message: str) -> list:
    return ["claude", "-p", message, "--model", model, "--system-prompt", system_prompt, "--json-schema", schema, *FLAGS]


def call(cmd: list, retries: int = 2) -> dict:
    """呼叫一次；沒拿到結構化輸出就重試。失敗那幾次的等值成本記在 _failed_cost_usd，summarize 會加進 cost_usd。"""
    last = None
    failed_cost = 0.0
    for attempt in range(retries + 1):
        p = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        try:
            d = json.loads(p.stdout)
        except json.JSONDecodeError:
            last = {"is_error": True, "stderr": p.stderr[-500:], "stdout": p.stdout[-500:]}
            continue
        if not d.get("is_error") and d.get("structured_output") is not None:
            d["_attempts"] = attempt + 1
            d["_failed_cost_usd"] = failed_cost
            return d
        failed_cost += d.get("total_cost_usd") or 0
        last = d
    last = dict(last or {})
    last["_attempts"] = retries + 1
    last["_failed_cost_usd"] = failed_cost - (last.get("total_cost_usd") or 0)
    last["is_error"] = True
    return last


def summarize(req_id: str, rep: int, d: dict, model: str) -> dict:
    u = d.get("usage") or {}
    in_tok = sum(u.get(k, 0) or 0 for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
    return {
        "id": req_id, "rep": rep, "ok": not d.get("is_error", False),
        "output": d.get("structured_output"),
        "input_tokens": in_tok, "output_tokens": u.get("output_tokens"),
        # 含重試時失敗那幾次的成本（2026-12-03 起；之前的 run 只記最後一次，見 MANIFEST 與 KEY_NUMBERS）
        "cost_usd": (d.get("total_cost_usd") or 0) + (d.get("_failed_cost_usd") or 0), "duration_ms": d.get("duration_ms"),
        "num_turns": d.get("num_turns"), "model": model, "attempts": d.get("_attempts"),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--requests", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="claude-haiku-5-5")
    ap.add_argument("--schema", default="schema/booking.schema.json")
    ap.add_argument("--calendar", default="data/calendar.json")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--ids", default="", help="逗號分隔，只跑這些 id")
    ap.add_argument("--context-mode", choices=["bookings", "free_slots"], default="bookings",
                    help="bookings：列出所有已存在預約（v0、v1）；free_slots：後端算好的空檔（v2）")
    ap.add_argument("--now-note", choices=["on", "off"], default="on",
                    help="在情境加一句「以情境時間為準」（見檔頭說明）；off 只用來重現 2026-12-02 的舊 run")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    prompt_p, schema_p, cal_p, req_p = (LAB / a.prompt, LAB / a.schema, LAB / a.calendar, LAB / a.requests)
    system_prompt, schema = prompt_p.read_text(encoding="utf-8"), schema_p.read_text(encoding="utf-8")
    cal = json.loads(cal_p.read_text(encoding="utf-8"))
    nn = a.now_note == "on"
    ctx = render_free_slots(cal, now_note=nn) if a.context_mode == "free_slots" else render_context(cal, now_note=nn)
    reqs = [json.loads(l) for l in req_p.read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.ids:
        keep = set(a.ids.split(","))
        reqs = [r for r in reqs if r["id"] in keep]

    if a.dry_run:
        cmd = build_cmd(a.model, f"$(cat {a.prompt})", f"$(cat {a.schema})", ctx + reqs[0]["text"])
        print(" \\\n  ".join(repr(x) if " " in x or "\n" in x else x for x in cmd))
        return 0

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
        d = call(build_cmd(a.model, system_prompt, schema, ctx + r["text"]))
        raw.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        return r["id"], k

    with cf.ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for i, (rid, k) in enumerate(ex.map(work, jobs), 1):
            if i % 10 == 0 or i == len(jobs):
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
        "prompt": a.prompt, "prompt_sha": sha(prompt_p), "schema_sha": sha(schema_p),
        "calendar": a.calendar, "calendar_sha": sha(cal_p), "context_mode": a.context_mode,
        "now_note": nn, "cli_injected_date": dt.date.today().isoformat(),
        "requests": a.requests, "requests_sha": sha(req_p), "n_requests": len(reqs), "repeat": a.repeat, "jobs": a.jobs,
        "n_ok": sum(x["ok"] for x in rows), "n_error": sum(not x["ok"] for x in rows),
        "flags": FLAGS,
    }
    (out / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("run", "model", "n_requests", "repeat", "n_ok", "n_error")}, ensure_ascii=False))
    return 0 if manifest["n_error"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
