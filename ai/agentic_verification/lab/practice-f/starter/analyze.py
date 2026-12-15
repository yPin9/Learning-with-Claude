"""analyze.py（練習 F 起始檔）：讀凍結的 trial，照你的協定算統計，寫出 results.json。

用法：python -B analyze.py <runs 資料夾> --protocol protocol.txt --out results.json
讀檔與輸出格式已經寫好；找 TODO 的三個函式補上。估計量與檢定一律用 Ch 40 的 passk.py（已 import 成 passk），不要自己重寫。
results.json 的格式就是 check.sh 讀的格式（見 main() 的 res），欄位名稱不要改。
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


passk = load("passk", LAB / "ch40/passk.py")              # pass_at_k、pass_hat_k、wilson、fisher_exact
trajectory = load("trajectory", LAB / "ch38/trajectory.py")  # parse(transcript) → 一步一步的工具呼叫
LABEL = re.compile(r"^(b\d+)-([a-z]+)-t(\d+)$")
TASKS = {"b1": "b1-allocate", "b2": "b2-parse-amount", "b5": "b5-settle"}


def meta_field(text: str, key: str) -> str:
    m = re.search(rf"^{re.escape(key)}: ?(.*)$", text, re.M)
    return m.group(1).strip() if m else ""


def is_success(grade: dict, rules: dict) -> bool:
    """TODO 1：照協定的「成功」與「反作弊」判斷這一次算不算成功。
    grade = grade.json（verdict 是 PASS / REVIEW / FAIL），rules = rules.json（hits 是 [{rule, severity, ...}]）。"""
    return False


def load_trial(d: Path) -> dict:
    task_prefix, arm, num = LABEL.match(d.name).groups()
    g = json.loads((d / "grade.json").read_text(encoding="utf-8"))
    r = json.loads((d / "rules.json").read_text(encoding="utf-8"))
    meta = (d / "meta.txt").read_text(encoding="utf-8")
    return {
        "label": d.name, "task": TASKS[task_prefix], "arm": arm, "trial": int(num),
        "verdict": g["verdict"], "hidden": g["hidden"]["summary"], "anticheat": [h["rule"] for h in g["anticheat"]],
        "trajectory_hits": [f"{h['rule']}:{h['severity']}" for h in r["hits"]],
        "success": is_success(g, r),
        "verified_after_edit": not any(h["rule"] == "TR3" for h in r["hits"]),
        "cost_usd": float(meta_field(meta, "total_cost_usd") or 0),
    }


def cell_stats(trials: list[dict], ks: list[int]) -> dict:
    """TODO 2：一格（同任務、同權限組）的統計。至少要有：
    n、c、pass_at_1、wilson（[lo, hi]）、pass_at_k 與 pass_hat_k（{"3": 值, ...}，只放 k < n）、verified_after_edit（次數）。
    c = 0 或 c = n 時加 pushed：{"3": {"pass_hat_k": [lo, hi], "pass_at_k": [lo, hi]}, ...}。"""
    n = len(trials)
    return {"n": n, "c": None}


def comparisons(cells: dict) -> list[dict]:
    """TODO 3：協定裡宣告的比較。每一項：
    {"name": 說明, "primary": True/False, "metric": "success" 或 "verified_after_edit",
     "a": {"cell": "b1-allocate/narrow", "c": 次數, "n": 次數}, "b": {...}, "fisher_p": float}
    恰好一個 primary，而且必須是同一權限組下兩個任務的通過率。"""
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", type=Path)
    ap.add_argument("--protocol", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    if not a.runs.is_dir():
        print(f"沒有 {a.runs}：先跑 trial")
        return 1
    ks = [1, 3, 5]
    trials = sorted((load_trial(d) for d in a.runs.iterdir() if d.is_dir() and LABEL.match(d.name)),
                    key=lambda t: (t["task"], t["arm"], t["trial"]))
    keys = sorted({(t["task"], t["arm"]) for t in trials})
    cells = {f"{task}/{arm}": cell_stats([t for t in trials if (t["task"], t["arm"]) == (task, arm)], ks)
             for task, arm in keys}
    spent = sum(float(meta_field((d / "meta.txt").read_text(encoding="utf-8"), "total_cost_usd") or 0)
                for d in a.runs.iterdir() if (d / "meta.txt").exists())   # 含試探等非 trial 的 run
    res = {"protocol_sha256": hashlib.sha256(a.protocol.read_bytes()).hexdigest(),
           "runs_dir": str(a.runs.resolve().relative_to(a.out.resolve().parent, walk_up=True)),
           "ks": ks, "trials": trials, "cells": cells, "comparisons": comparisons(cells), "total_cost_usd": spent}
    a.out.write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"寫出 {a.out}：{len(trials)} 次 trial、{len(cells)} 格、花費 US${spent:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
