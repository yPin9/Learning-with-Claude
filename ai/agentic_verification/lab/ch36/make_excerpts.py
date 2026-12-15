"""從排行榜原始資料切出本章用到的小片段（只在 CH36_FETCH=1 時由 run.sh 呼叫）。

用法：python -I make_excerpts.py <swebench leaderboards.json> <terminal-bench submissions 目錄> <輸出目錄> <swe 來源 commit> <tb 來源 commit>
輸出兩個 JSON；run.sh 會拿它們和 frozen/leaderboards/ 裡的凍結版比對，差異就是「排行榜在這段時間變了」。
"""

import json
import pathlib
import sys

swe_path, tb_dir, out_dir, swe_commit, tb_commit = sys.argv[1:6]
out = pathlib.Path(out_dir)
out.mkdir(parents=True, exist_ok=True)

# ---- SWE-bench Verified：同一個模型（Claude 4 Sonnet）的單一模型、單次嘗試提交，以及 mini-SWE-agent 的同日批次
KEEP = ("name", "agent", "date", "resolved", "cost", "instance_cost", "instance_calls", "checked", "tags", "folder")
SONNET4 = {"Model: claude-4-sonnet-20250514", "Model: claude-sonnet-4-20250514", "Model: claude-4-sonnet"}
boards = {b["name"]: b["results"] for b in json.load(open(swe_path))["leaderboards"]}
rows = []
for r in boards["Verified"]:
    models = [t for t in r["tags"] if t.startswith("Model:")]
    attempts = [t for t in r["tags"] if t.startswith("System: Attempts")]
    single_model_single_try = len(models) == 1 and attempts == ["System: Attempts - 1"]
    if single_model_single_try and models[0] in SONNET4:
        rows.append({"group": "same-model", **{k: r[k] for k in KEEP}})
    elif "Mini:" in " ".join(r["tags"]) and r["date"] in ("2026-02-17", "2025-11-18", "2026-02-26"):
        rows.append({"group": "mini-swe-agent", **{k: r[k] for k in KEEP}})
swe = {"source": "https://github.com/SWE-bench/swe-bench.github.io/blob/master/data/leaderboards.json",
       "source_commit": swe_commit, "rows": sorted(rows, key=lambda r: (r["group"], -r["resolved"]))}
(out / "swebench_verified_excerpt.json").write_text(json.dumps(swe, ensure_ascii=False, indent=1) + "\n")

# ---- Terminal-Bench：只取 4-1-0 榜（沒有 leaderboard 欄位的舊檔屬於 4-0-0，不混在一起比）
tb_rows = []
for f in sorted(pathlib.Path(tb_dir).glob("*.json")):
    d = json.loads(f.read_text())
    if d.get("leaderboard") != "4-1-0":
        continue
    m, s = d["metrics"], d["source_filter"]
    tb_rows.append({"file": f.name, "model": s["model_name"], "agent": s["agent"], "agent_version": s["agent_version"],
                    "reasoning_effort": s["reasoning_effort"], "accuracy": m["accuracy"],
                    "ci95": m["accuracy_ci95_half_width"], "n_trials": m["n_trials"], "pass_at_5": m["pass_at_5"],
                    "total_cost_usd": m["total_cost_usd"], "disqualified": len(d.get("disqualified_trials") or [])})
tb = {"source": "https://github.com/harbor-framework/terminal-bench/tree/main/leaderboard/submissions",
      "source_commit": tb_commit, "leaderboard": "4-1-0", "rows": sorted(tb_rows, key=lambda r: -r["accuracy"])}
(out / "terminal_bench_4-1-0_excerpt.json").write_text(json.dumps(tb, ensure_ascii=False, indent=1) + "\n")
print(f"swe rows={len(swe['rows'])} tb rows={len(tb['rows'])}")
