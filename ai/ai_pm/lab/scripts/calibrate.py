#!/usr/bin/env python3
"""校準 AI 評審：拿作者標註（labels）對照 judge 的判決，算每條判準的 TPR、TNR，並校正觀測到的通過率。

定義（以「通過」為正類）：
  TPR = 評審判通過 ÷ 標註為通過     （真的好的，評審認得出來的比例）
  TNR = 評審判不通過 ÷ 標註為不通過 （真的壞的，評審抓得到的比例）
  校正後通過率（Rogan & Gladen 1978）：θ = (p_obs + TNR − 1) ÷ (TPR + TNR − 1)，夾在 [0, 1]
  標註適用、評審回 applies=false 的筆不計入 TPR／TNR，另外列在 na_mismatch_ids（文字輸出只在有的時候印一行）。
  信賴區間：對「評審在 test 集上的判決」與「要估計的那批輸出」一起做 bootstrap（固定 seed）。
  bootstrap 以「請求」為單位群聚重抽：校準池裡同一句話有 v1-、v0- 兩筆輸出，測試集每題有 3 次重跑，
  它們不是彼此獨立的樣本，逐筆重抽會讓信賴區間偏窄（2026-12-03 修正）。

用法（在 lab/ 底下）：
  uv run python scripts/calibrate.py --labels labels/calib_pool_author_judged.jsonl \
      --judge runs/judge_v2_on_calib --split labels/split.json [--target runs/judge_on_testset_v2]
labels 每行：{"id": "A001", "criteria": {"CR-J1": "pass"|"fail"|"na", ...}, "rationale": {...}}
judge results.jsonl 每行：{"id": "A001", "output": {"criteria": [{"id": "CR-J1", "applies": true, "pass": false, "reason": "..."}]}}
split.json：{"dev": [...ids], "test": [...ids]}
"""
import argparse
import json
import pathlib
import random
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent


def jl(p: pathlib.Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def cluster(key: str) -> str:
    """群聚單位：去掉校準池的 v0-／v1- 前綴與重跑編號 #rN，剩下原始請求編號。"""
    k = key.split("#")[0]
    return k.split("-", 1)[1] if k[:3] in ("v0-", "v1-") else k


def cluster_resample(items: list, keyf, rng) -> list:
    groups = {}
    for it in items:
        groups.setdefault(keyf(it), []).append(it)
    keys = sorted(groups)
    out = []
    for _ in keys:
        out += groups[rng.choice(keys)]
    return out


def judge_map(run: pathlib.Path) -> dict:
    """回傳 {鍵: {判準: pass/fail/na}}；只有一次重跑時鍵是 id，多次重跑時是 id#rN。"""
    rows = jl(run / "results.jsonl")
    multi = any(x.get("rep", 1) != 1 for x in rows)
    out = {}
    for x in rows:
        crit = {}
        for c in ((x.get("output") or {}).get("criteria") or []):
            crit[c["id"]] = "na" if not c.get("applies", True) else ("pass" if c.get("pass") else "fail")
        out[f"{x['id']}#r{x.get('rep', 1)}" if multi else x["id"]] = crit
    return out


def rates(pairs):
    tp = sum(1 for l, j in pairs if l == "pass" and j == "pass")
    fn = sum(1 for l, j in pairs if l == "pass" and j == "fail")
    tn = sum(1 for l, j in pairs if l == "fail" and j == "fail")
    fp = sum(1 for l, j in pairs if l == "fail" and j == "pass")
    tpr = tp / (tp + fn) if tp + fn else None
    tnr = tn / (tn + fp) if tn + fp else None
    return {"n": len(pairs), "TP": tp, "FN": fn, "TN": tn, "FP": fp, "TPR": tpr, "TNR": tnr}


def corrected(p_obs, tpr, tnr):
    if tpr is None or tnr is None or tpr + tnr - 1 <= 0:
        return None
    return min(1.0, max(0.0, (p_obs + tnr - 1) / (tpr + tnr - 1)))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", required=True)
    ap.add_argument("--judge", required=True)
    ap.add_argument("--split", required=True)
    ap.add_argument("--target", help="要估計通過率的 judge run（預設＝--judge 的 test 集）")
    ap.add_argument("--boot", type=int, default=2000)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    labels = {x["id"]: x["criteria"] for x in jl(LAB / a.labels)}
    judge = judge_map(LAB / a.judge)
    split = json.loads((LAB / a.split).read_text(encoding="utf-8"))
    crits = sorted({c for v in labels.values() for c in v})
    target = judge_map(LAB / a.target) if a.target else {k: v for k, v in judge.items() if k in set(split["test"])}
    rng = random.Random(20261202)
    report = {}
    for c in crits:
        report[c] = {}
        for part in ("dev", "test"):
            pairs = [(labels[i][c], judge.get(i, {}).get(c, "na")) for i in split[part]
                     if i in labels and labels[i].get(c, "na") != "na" and judge.get(i, {}).get(c, "na") != "na"]
            disagree = [i for i in split[part] if i in labels and labels[i].get(c, "na") != "na"
                        and judge.get(i, {}).get(c, "na") not in ("na", labels[i][c])]
            # 標註認為適用、評審卻回 applies=false（或缺這條）：不算進 TPR／TNR，但要列出來，否則分歧會被藏起來（2026-12-03 追加）
            na_mismatch = [i for i in split[part] if i in labels and labels[i].get(c, "na") != "na"
                           and judge.get(i, {}).get(c, "na") == "na" and i in judge]
            r = rates(pairs)
            r["disagree_ids"] = disagree
            r["na_mismatch_ids"] = na_mismatch
            report[c][part] = r
        tst = report[c]["test"]
        tvals = [(k, v.get(c, "na")) for k, v in target.items() if v.get(c, "na") != "na"]
        p_obs = sum(1 for _, v in tvals if v == "pass") / len(tvals) if tvals else None
        est = corrected(p_obs, tst["TPR"], tst["TNR"]) if p_obs is not None else None
        test_pairs = [(i, labels[i][c], judge.get(i, {}).get(c, "na")) for i in split["test"]
                      if i in labels and labels[i].get(c, "na") != "na" and judge.get(i, {}).get(c, "na") != "na"]
        boots = []
        for _ in range(a.boot if tvals and test_pairs else 0):
            tp_s = [(l, j) for _, l, j in cluster_resample(test_pairs, lambda t: cluster(t[0]), rng)]
            tv_s = cluster_resample(tvals, lambda t: cluster(t[0]), rng)
            rr = rates(tp_s)
            e = corrected(sum(1 for _, v in tv_s if v == "pass") / len(tv_s), rr["TPR"], rr["TNR"])
            if e is not None:
                boots.append(e)
        boots.sort()
        ci = (boots[int(0.025 * len(boots))], boots[int(0.975 * len(boots)) - 1]) if len(boots) > 40 else None
        report[c]["estimate"] = {"n_target": len(tvals), "p_obs": p_obs, "corrected": est, "ci95": ci}
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0
    f = lambda v: "  —  " if v is None else f"{v:.2f}"
    for c in crits:
        print(f"{c}")
        for part in ("dev", "test"):
            r = report[c][part]
            print(f"  {part:4} n={r['n']:3}  TP={r['TP']:3} FN={r['FN']:3} TN={r['TN']:3} FP={r['FP']:3}  TPR={f(r['TPR'])}  TNR={f(r['TNR'])}  disagree={len(r['disagree_ids'])}")
            if r["na_mismatch_ids"]:
                print(f"       標註適用、評審判不適用（不計入上面的 n）：{', '.join(r['na_mismatch_ids'])}")
        e = report[c]["estimate"]
        ci = f"[{e['ci95'][0]:.2f}, {e['ci95'][1]:.2f}]" if e["ci95"] else "—"
        print(f"  estimate on {e['n_target']} outputs: observed pass {f(e['p_obs'])} → corrected {f(e['corrected'])}  95% CI {ci}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
