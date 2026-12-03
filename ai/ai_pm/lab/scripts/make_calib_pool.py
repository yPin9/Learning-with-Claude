#!/usr/bin/env python3
"""把兩個凍結 run 合成評審校準池 runs/calib_pool（不呼叫模型，只複製與改編號）。

來源：
  runs/analysis_v1        booking_v1 × analysis_100（100 筆）→ 編號前綴 v1-
  runs/analysis_v0_dense  booking_v0 × analysis_100 的 55 筆判斷型題目 → 編號前綴 v0-
兩個 run 用同一份密集行事曆（data/calendar_dense.json）與同一種情境（bookings），
所以評審看到的情境一致。加入 v0 的輸出是為了讓校準池裡有足夠的負例。

用法（在 lab/ 底下）：uv run python scripts/make_calib_pool.py
產出：runs/calib_pool/{results.jsonl,grades.jsonl,raw/,MANIFEST.json}、data/requests/calib_pool.jsonl
"""
import json
import pathlib
import shutil
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
SOURCES = [("v1-", "runs/analysis_v1"), ("v0-", "runs/analysis_v0_dense")]
OUT = LAB / "runs" / "calib_pool"


def jl(p):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def main() -> int:
    reqs = {r["id"]: r for r in jl(LAB / "data/requests/analysis_100.jsonl")}
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "raw").mkdir(parents=True)
    results, grades, pool_reqs, mans = [], [], [], []
    for prefix, run in SOURCES:
        man = json.loads((LAB / run / "MANIFEST.json").read_text(encoding="utf-8"))
        mans.append(man)
        for r in jl(LAB / run / "results.jsonl"):
            src = r["id"]
            r = dict(r, id=prefix + src, source_run=run, source_id=src)
            results.append(r)
            shutil.copy(LAB / run / "raw" / f"{src}__r{r['rep']}.json", OUT / "raw" / f"{prefix}{src}__r{r['rep']}.json")
            q = dict(reqs[src], id=prefix + src, source_id=src)
            pool_reqs.append(q)
        for g in jl(LAB / run / "grades.jsonl"):
            grades.append(dict(g, id=prefix + g["id"], source_id=g["id"]))
    cal = {m["calendar"] for m in mans}
    ctx = {m["context_mode"] for m in mans}
    if len(cal) != 1 or len(ctx) != 1:
        print(f"來源 run 的行事曆或情境不一致：{cal} {ctx}", file=sys.stderr)
        return 1
    dump = lambda rows: "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows)
    (OUT / "results.jsonl").write_text(dump(results), encoding="utf-8")
    (OUT / "grades.jsonl").write_text(dump(grades), encoding="utf-8")
    (LAB / "data/requests/calib_pool.jsonl").write_text(dump(pool_reqs), encoding="utf-8")
    manifest = {
        "run": "runs/calib_pool", "composite": True,
        "note": "由 scripts/make_calib_pool.py 從兩個凍結 run 合成，沒有新的模型呼叫",
        "sources": [{"prefix": p, "run": r, "prompt": m["prompt"], "prompt_sha": m["prompt_sha"], "n": m["n_ok"],
                     "created": m["created"], "model": m["model"], "claude_cli": m["claude_cli"]}
                    for (p, r), m in zip(SOURCES, mans)],
        "calendar": cal.pop(), "context_mode": ctx.pop(), "requests": "data/requests/calib_pool.jsonl",
        "n_requests": len(results), "n_ok": sum(x["ok"] for x in results), "n_error": sum(not x["ok"] for x in results),
        "det_pass": sum(g["det_pass"] for g in grades),
    }
    (OUT / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: manifest[k] for k in ("n_requests", "n_ok", "n_error", "det_pass")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
