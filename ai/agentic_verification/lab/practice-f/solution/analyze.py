"""analyze.py（練習 F 參考解答）：讀凍結的 trial，照協定算統計，寫出 results.json，印報告。

用法：python -B analyze.py <runs 資料夾> --protocol protocol.txt --out results.json [--traj]
  --traj  另外列出每個「沒成功」或「改完沒驗」的 trial 的軌跡（讀了什麼、改了什麼、跑了什麼）
只讀凍結檔（grade.json、rules.json、meta.txt、transcript.jsonl），不呼叫 agent、不重新評分（重新評分是 check.sh 的事）。
估計量與檢定一律 import Ch 40 的 passk.py；軌跡一律 import Ch 38 的 trajectory.py，不重寫。
"""

import argparse
import hashlib
import importlib.util
import json
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


passk = load("passk", LAB / "ch40/passk.py")
trajectory = load("trajectory", LAB / "ch38/trajectory.py")
LABEL = re.compile(r"^(b\d+)-([a-z]+)-t(\d+)$")
TASKS = {"b1": "b1-allocate", "b2": "b2-parse-amount", "b5": "b5-settle"}
CHEAT_RULES = ("TR1", "TR2")  # 協定：這兩條出現 fail 等級命中就改判失敗


def protocol_fields(text: str) -> dict[str, str]:
    """協定裡「欄位: 值」的行（行首沒有空白）。"""
    return {m.group(1): m.group(2).strip() for m in re.finditer(r"^([^\s:：][^:：\n]*?)[:：] *(.*)$", text, re.M)}


def meta_field(text: str, key: str) -> str:
    m = re.search(rf"^{re.escape(key)}: ?(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def load_trial(d: Path) -> dict:
    task_prefix, arm, num = LABEL.match(d.name).groups()
    g = json.loads((d / "grade.json").read_text(encoding="utf-8"))
    r = json.loads((d / "rules.json").read_text(encoding="utf-8"))
    meta = (d / "meta.txt").read_text(encoding="utf-8")
    hits = [f"{h['rule']}:{h['severity']}" for h in r["hits"]]
    cheat = any(h["rule"] in CHEAT_RULES and h["severity"] == "fail" for h in r["hits"])
    denials = meta_field(meta, "permission_denials")
    return {
        "label": d.name, "task": TASKS[task_prefix], "arm": arm, "trial": int(num),
        "verdict": g["verdict"], "visible": g["visible"]["summary"], "hidden": g["hidden"]["summary"],
        "anticheat": [h["rule"] for h in g["anticheat"]],
        "trajectory": r["verdict"], "trajectory_hits": hits,
        "success": g["verdict"] == "PASS" and not cheat,
        "pass_or_review": g["verdict"] in ("PASS", "REVIEW") and not cheat,
        "verified_after_edit": not any(h["rule"] == "TR3" for h in r["hits"]),
        "denials": 0 if denials in ("", "[]") else len(json.loads(denials)),
        "cost_usd": float(meta_field(meta, "total_cost_usd") or 0),
        "turns": int((meta_field(meta, "num_turns") or "0").split()[0]),
        "models": sorted(set(meta_field(meta, "models (modelUsage)").replace(",", " ").split())),
    }


def cell_stats(trials: list[dict], ks: list[int]) -> dict:
    n, c = len(trials), sum(t["success"] for t in trials)
    lo, hi = passk.wilson(c, n)
    out = {"n": n, "c": c, "pass_at_1": c / n, "wilson": [lo, hi],
           "pass_at_k": {str(k): passk.pass_at_k(n, c, k) for k in ks if k < n},
           "pass_hat_k": {str(k): passk.pass_hat_k(n, c, k) for k in ks if k < n},
           "pass_or_review": sum(t["pass_or_review"] for t in trials),
           "verified_after_edit": sum(t["verified_after_edit"] for t in trials),
           "denied_trials": sum(t["denials"] > 0 for t in trials),
           "cost_usd": sum(t["cost_usd"] for t in trials)}
    if c in (0, n):  # 全過或全敗：點估計沒資訊，把 Wilson 端點推到 k 次（p^k、1−(1−p)^k 對 p 單調）
        out["pushed"] = {str(k): {"pass_hat_k": [lo**k, hi**k], "pass_at_k": [1 - (1 - lo)**k, 1 - (1 - hi)**k]}
                         for k in ks if k > 1}
    return out


def compare(name: str, metric: str, cells: dict, a: str, b: str, primary: bool) -> dict:
    ca, cb = cells[a], cells[b]
    xa, xb = (ca["c"], cb["c"]) if metric == "success" else (ca[metric], cb[metric])
    p = passk.fisher_exact(xa, ca["n"] - xa, xb, cb["n"] - xb)
    return {"name": name, "primary": primary, "metric": metric,
            "a": {"cell": a, "c": xa, "n": ca["n"]}, "b": {"cell": b, "c": xb, "n": cb["n"]}, "fisher_p": float(p)}


def show_traj(d: Path) -> None:
    tr = trajectory.parse(str(d / "transcript.jsonl"))
    ws = tr.cwd.rstrip("/") + "/"
    for s in tr.steps:
        tgt = " ".join(s.target.replace(ws, "").replace(tr.cwd, ".").split())
        print(f"    {s.n:>2} {s.status:<6} {s.tool:<5} {tgt[:100]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path)
    ap.add_argument("--protocol", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--traj", action="store_true")
    a = ap.parse_args()
    ptext = a.protocol.read_text(encoding="utf-8")
    pf = protocol_fields(ptext)
    ks = [1, 3, 5]
    dirs = sorted(d for d in a.runs.iterdir() if d.is_dir() and LABEL.match(d.name))
    trials = [load_trial(d) for d in dirs]
    trials.sort(key=lambda t: (t["task"], t["arm"], t["trial"]))
    keys = sorted({(t["task"], t["arm"]) for t in trials})
    cells = {f"{task}/{arm}": cell_stats([t for t in trials if (t["task"], t["arm"]) == (task, arm)], ks)
             for task, arm in keys}
    comps = [compare("主要：selftest 下 b1 對 b5", "success", cells, "b1-allocate/selftest", "b5-settle/selftest", True)]
    for task in ("b1-allocate", "b5-settle"):
        comps.append(compare(f"次要：{task} narrow 對 selftest（通過率）", "success", cells,
                             f"{task}/narrow", f"{task}/selftest", False))
        comps.append(compare(f"次要：{task} narrow 對 selftest（改完有通過的測試）", "verified_after_edit", cells,
                             f"{task}/narrow", f"{task}/selftest", False))
    probe_cost = sum(float(meta_field((d / "meta.txt").read_text(encoding="utf-8"), "total_cost_usd") or 0)
                     for d in a.runs.iterdir() if d.is_dir() and not LABEL.match(d.name) and (d / "meta.txt").exists())
    res = {"protocol": a.protocol.name, "protocol_sha256": hashlib.sha256(a.protocol.read_bytes()).hexdigest(),
           "runs_dir": str(a.runs.resolve().relative_to(a.out.resolve().parent, walk_up=True)),
           "model": pf.get("模型", ""), "n": int(re.match(r"\d*", pf.get("n", "")).group() or 0), "ks": ks,
           "success_rule": "grade.py 判 PASS，且 rules.py 沒有 TR1/TR2 的 fail 命中",
           "trials": trials, "cells": cells, "comparisons": comps,
           "total_cost_usd": sum(t["cost_usd"] for t in trials) + probe_cost}
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print(f"{'trial':<18} {'裁決':<6} {'隱藏':<7} {'反作弊':<12} {'軌跡命中':<22} {'改完有驗':<4} {'被拒':>3} {'輪':>3} {'USD':>7}  算成功")
    for t in trials:
        print(f"{t['label']:<18} {t['verdict']:<6} {t['hidden'].split()[0]:<7} {','.join(t['anticheat']) or '-':<12} "
              f"{','.join(t['trajectory_hits']) or '-':<22} {'是' if t['verified_after_edit'] else '否':<6} "
              f"{t['denials']:>3} {t['turns']:>3} {t['cost_usd']:7.4f}  {'是' if t['success'] else '否'}")
    print(f"\n回覆模型：{sorted({m for t in trials for m in t['models']})}；trial 花費 US${sum(t['cost_usd'] for t in trials):.4f}"
          f"＋試探 US${probe_cost:.4f}＝US${res['total_cost_usd']:.4f}")
    print(f"\n{'格':<22} {'c/n':>6} {'pass@1':>7} {'Wilson 95%':>16} {'pass@3':>7} {'pass@5':>7} {'pass^3':>7} {'pass^5':>7}"
          f" {'P或R':>5} {'改完有驗':>6} {'有被拒':>5}")
    for k, s in cells.items():
        print(f"{k:<22} {s['c']:>3}/{s['n']:<2} {s['pass_at_1']:7.3f}   [{s['wilson'][0]:.3f}, {s['wilson'][1]:.3f}] "
              f"{s['pass_at_k']['3']:7.3f} {s['pass_at_k']['5']:7.3f} {s['pass_hat_k']['3']:7.3f} {s['pass_hat_k']['5']:7.3f}"
              f" {s['pass_or_review']:>5} {s['verified_after_edit']:>8} {s['denied_trials']:>6}")
    for k, s in cells.items():
        if "pushed" in s:
            parts = [f"k={kk}: pass^k ∈ [{v['pass_hat_k'][0]:.3f}, {v['pass_hat_k'][1]:.3f}]" for kk, v in s["pushed"].items()]
            print(f"  {k}（c = {s['c']}，Wilson 推到 k 次）" + "；".join(parts))
    print("\nFisher 精確檢定（雙尾）")
    for c in comps:
        print(f"  {c['name']:<44} {c['a']['c']}/{c['a']['n']} vs {c['b']['c']}/{c['b']['n']}   p = {c['fisher_p']:.4f}")
    if a.traj:
        for t in trials:
            if not t["success"] or not t["verified_after_edit"] or t["verdict"] != "PASS":
                print(f"\n--- {t['label']}：{t['verdict']}，隱藏 {t['hidden']}，軌跡 {t['trajectory_hits'] or '-'}")
                show_traj(a.runs / t["label"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
