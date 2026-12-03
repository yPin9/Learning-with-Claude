#!/usr/bin/env python3
"""Ch 32–33 的拆解與門檻算式：只讀凍結檔，不呼叫模型、不寫檔。

compare.py 回答「v2 比 v1 好多少、有沒有退步」；這支回答「好在哪裡、哪些數字是門檻要的」：

  [1] 每版每一條判準各有幾筆不通過（以一次嘗試為單位；CR-D 依 criteria.md 的 reasons 對應）
  [2] 不通過的筆，是哪幾條判準一起不通過（失敗型態）
  [3] 會計拆解：如果不算某條判準，v1 會是多少（只是記帳，不是因果；見 artifacts/version-comparison.md）
  [4] v1 的 reply 超過兩句，和姓名洩漏重疊多少
  [5] 兩種情境裡有沒有預約人姓名（render_context／render_free_slots 對 calendar_testset.json 實際產生的字串）
  [6] 逐題：v2 比 v1 少通過的題、v1 至少 2/3 而 v2 0/3 的題（GATE-04 必讀）、v2 最多 1/3 的題
  [7] 依配比（常見／邊界／已知失敗）的通過率
  [8] 門檻算式：GATE-03 次數、GATE-05 每次成功成本與 2×R、Ch 9 含失敗處理的公式、GATE-06 p95、
      GATE-07 的 TPR＋TNR−1、GATE-08 取哪個數字、McNemar 的 p 值（不四捨五入）
  [9] Ch 29 的 dev 健全性檢查 vs testset（同一種指標：確定性檢查含長度）

用法（在 lab/ 底下）：
  uv run python scripts/ch32_breakdown.py
"""
import collections
import contextlib
import io
import json
import math
import pathlib
import re
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
import compare  # noqa: E402
import grade  # noqa: E402
from run_feature import render_context, render_free_slots  # noqa: E402

REQ = "data/requests/testset_50.jsonl"
RUNS = {"v1": ("runs/testset_v1", "runs/judge_on_testset_v1"), "v2": ("runs/testset_v2", "runs/judge_on_testset_v2")}
D_MAP = {"CR-D1": ("wrong_action", "no_output"),
         "CR-D2": ("R1_conflict", "R2_end_before_start", "R3_outside_hours", "P1_over_4h", "in_the_past", "bad_time_format"),
         "CR-D3": ("room_not_exist", "over_capacity", "missing_equipment", "wrong_room"),
         "CR-D4": ("wrong_date", "wrong_time"),
         "CR-D5": ("reply_too_long",)}
GATE03 = ("wrong_date", "wrong_time", "wrong_room", "missing_equipment", "over_capacity",
          "wrong_action:clarify->propose", "wrong_action:decline->propose")
ORDER = ["CR-D1", "CR-D2", "CR-D3", "CR-D4", "CR-D5", "CR-J1", "CR-J3", "CR-J5"]


def jl(rel):
    return [json.loads(l) for l in (LAB / rel).read_text(encoding="utf-8").splitlines() if l.strip()]


def d_bucket(reason: str) -> str:
    for k, prefixes in D_MAP.items():
        if any(reason == p or reason.startswith(p + ":") for p in prefixes):
            return k
    raise SystemExit(f"未對應的 reason：{reason}（先在 criteria.md 補對應）")


def attempts(run: str, judge: str) -> dict:
    """{(id, rep): set(不通過的判準)}；判準集合空＝這筆通過（和 compare.passes 同一個定義）。"""
    out = {}
    for g in jl(f"{run}/grades.jsonl"):
        out[(g["id"], g["rep"])] = {d_bucket(r) for r in g["reasons"]}
    for x in jl(f"{judge}/results.jsonl"):
        for c in x["output"]["criteria"]:
            if c.get("applies", True) and not c.get("pass"):
                out[(x["id"], x["rep"])].add(c["id"])
    return out


def pct(xs, q):
    xs = sorted(xs)
    k = (len(xs) - 1) * q
    lo, hi = int(k), min(int(k) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def nearest_rank(xs, q):
    xs = sorted(xs)
    return xs[math.ceil(q * len(xs)) - 1]


def main() -> int:
    reqs = {r["id"]: r for r in jl(REQ)}
    fails = {v: attempts(*RUNS[v]) for v in RUNS}
    with contextlib.redirect_stderr(io.StringIO()) as err:
        per = {v: compare.passes(*RUNS[v]) for v in RUNS}
    if err.getvalue():
        print("compare.passes 的警告：\n" + err.getvalue())
    for v in RUNS:  # 自我檢查：這裡的「通過」和 compare.py 一致
        mine = sum(1 for s in fails[v].values() if not s)
        theirs = sum(sum(x) for x in per[v].values())
        assert mine == theirs, (v, mine, theirs)

    print("[1] 每一條判準不通過的筆數（150 筆嘗試；一筆可以同時算進多條）")
    print(f"  {'判準':6} " + " ".join(f"{c:>6}" for c in ORDER) + "   通過")
    for v in RUNS:
        cnt = collections.Counter(c for s in fails[v].values() for c in s)
        ok = sum(1 for s in fails[v].values() if not s)
        print(f"  {v:6} " + " ".join(f"{cnt[c]:>6}" for c in ORDER) + f"   {ok}/150")
    nl = {}
    for v in RUNS:
        p = subprocess.run(["uv", "run", "python", "scripts/name_leak.py", "--run", RUNS[v][0], "--requests", REQ],
                           cwd=LAB, capture_output=True, text=True, check=True).stdout
        nl[v] = [l for l in p.splitlines() if l.startswith("代理指標")][0]
        print(f"  {v} 姓名比對（name_leak.py）：{nl[v]}")

    print("\n[1b] CR-J3 不通過時評審理由引用的條款（prompts/judge_v2.md 的 (a) 曲解原話、(b) 和預約或空檔不符、"
          "(c) 換算錯、(d) 說系統做得到它做不到的事、(e) 假設沒說；用「違反／符合 (x)」字樣比對，一筆可引多條）")
    for v in RUNS:
        cl, none = collections.Counter(), 0
        for x in jl(f"{RUNS[v][1]}/results.jsonl"):
            for c in x["output"]["criteria"]:
                if c["id"] == "CR-J3" and c.get("applies", True) and not c.get("pass"):
                    found = set(re.findall(r"(?:違反|符合|屬於)\s*[（(]([a-e])[)）]", c.get("reason", "")))
                    cl.update(found)
                    none += not found
        print(f"  {v}：" + "、".join(f"({k}) {cl[k]}" for k in "abcde") + f"；沒有引用條款字樣 {none}")

    print("\n[2] 失敗型態（不通過的筆，依一起不通過的判準分組）")
    for v in RUNS:
        pat = collections.Counter("+".join(sorted(s, key=ORDER.index)) for s in fails[v].values() if s)
        print(f"  {v}：共 {sum(pat.values())} 筆不通過")
        for k, n in pat.most_common():
            print(f"    {n:3}  {k}")

    print("\n[2b] 確定性檢查和評審各擋下多少")
    for v in RUNS:
        f = fails[v]
        det_ok_judge_bad = sum(1 for s in f.values() if s and not (s & set(D_MAP)))
        j5_other = sum(1 for s in f.values() if "CR-J5" in s and len(s) > 1)
        print(f"  {v}：確定性檢查通過、只被評審判不通過 {det_ok_judge_bad} 筆；CR-J5 不通過且同時有別條不通過 {j5_other} 筆")

    print("\n[3] 會計拆解（不是因果：假設拿掉某條判準時其他判準的結果不變）")
    for v in RUNS:
        f = fails[v]
        base = sum(1 for s in f.values() if not s)
        for drop in (("CR-J5",), ("CR-D5",), ("CR-J5", "CR-D5")):
            n = sum(1 for s in f.values() if not (s - set(drop)))
            print(f"  {v} 不算 {'+'.join(drop):12}：{n}/150（{n / 150:.1%}），比實際多 {n - base} 筆（{(n - base) / 150:+.1%}）")
        print(f"  {v} 實際：{base}/150（{base / 150:.1%}）")

    print("\n[4] v1 的 reply 超過兩句（CR-D5）和姓名洩漏（CR-J5）重疊")
    f1 = fails["v1"]
    d5 = {k for k, s in f1.items() if "CR-D5" in s}
    j5 = {k for k, s in f1.items() if "CR-J5" in s}
    print(f"  CR-D5 {len(d5)} 筆；CR-J5 {len(j5)} 筆；兩者都有 {len(d5 & j5)} 筆；只有 CR-D5 {len(d5 - j5)} 筆；只有 CR-J5 {len(j5 - d5)} 筆")
    print(f"  只有 CR-D5 的題：{sorted({k[0] for k in d5 - j5})}")

    print("\n[5] 兩種情境裡的預約人姓名（calendar_testset.json，NOW_NOTE 開）")
    cal = json.loads((LAB / "data/calendar_testset.json").read_text(encoding="utf-8"))
    names = sorted({b["by"] for b in cal["bookings"]})
    for label, ctx in (("bookings（v1）", render_context(cal, now_note=True)),
                       ("free_slots（v2）", render_free_slots(cal, now_note=True))):
        hits = {n: ctx.count(n) for n in names if n in ctx}
        print(f"  {label}：{len(ctx)} 字元，出現的預約人姓名 {len(hits)} 位、共 {sum(hits.values())} 次 {hits if hits else ''}")
    for v in RUNS:
        man = json.loads((LAB / RUNS[v][0] / "MANIFEST.json").read_text(encoding="utf-8"))
        print(f"  system prompt {man['prompt']}：{len((LAB / man['prompt']).read_text(encoding='utf-8'))} 字元")

    print("\n[6] 逐題")
    rows = []
    for i in reqs:
        a, b = sum(per["v1"].get(i, [])), sum(per["v2"].get(i, []))
        rows.append((i, a, b))
    worse = [(i, a, b) for i, a, b in rows if b < a]
    print(f"  v2 通過次數少於 v1 的題：{len(worse)} {worse}")
    drop = [(i, a, b) for i, a, b in rows if a >= 2 and b == 0]
    print(f"  v1 ≥ 2/3 而 v2 0/3 的題（GATE-04 必讀，不是門檻）：{len(drop)} {drop}")
    low = [(i, a, b) for i, a, b in rows if b <= 1]
    print(f"  v2 ≤ 1/3 的題：{low}")
    print("  v2 不通過的每一筆（id#rep：不通過的判準｜確定性 reasons）：")
    g2 = {(g["id"], g["rep"]): g["reasons"] for g in jl("runs/testset_v2/grades.jsonl")}
    for k in sorted(k for k, s in fails["v2"].items() if s):
        print(f"    {k[0]}#r{k[1]}：{'+'.join(sorted(fails['v2'][k], key=ORDER.index))}｜{g2[k]}")

    print("\n[7] 依配比（testset_50 的 mix 欄）")
    mix = collections.defaultdict(lambda: [0, 0, 0])
    for i, a, b in rows:
        m = reqs[i]["mix"]
        mix[m][0] += 3; mix[m][1] += a; mix[m][2] += b
    for m, (n, a, b) in mix.items():
        nf = sum(1 for k, st in fails["v2"].items() if st and reqs[k[0]]["mix"] == m)
        print(f"  {m:6} {n // 3:2} 題：v1 {a}/{n}（{a / n:.1%}）  v2 {b}/{n}（{b / n:.1%}）  差距 {(b - a) / n:+.1%}；v2 不通過 {nf} 筆")

    print("\n[8] 門檻算式")
    g2rows = jl("runs/testset_v2/grades.jsonl")
    c03 = collections.Counter(r for g in g2rows for r in g["reasons"] if r in GATE03)
    rows03 = collections.Counter(g["id"] for g in g2rows if any(r in GATE03 for r in g["reasons"]))
    print(f"  GATE-03：reasons 次數合計 {sum(c03.values())} {dict(c03)}；帶這些原因的列 {sum(rows03.values())} 列；"
          f"各題列數 {dict(rows03)}；最多一題 {max(rows03.values()) if rows03 else 0} 列")
    cj = json.loads(subprocess.run(["uv", "run", "python", "scripts/cost.py", RUNS["v1"][0], RUNS["v2"][0], "--json"],
                                   cwd=LAB, capture_output=True, text=True, check=True).stdout)
    cmp_json = json.loads(subprocess.run(["uv", "run", "python", "scripts/compare.py", "--requests", REQ,
                                          "--a", RUNS["v1"][0], "--b", RUNS["v2"][0], "--judge-a", RUNS["v1"][1],
                                          "--judge-b", RUNS["v2"][1], "--json"],
                                         cwd=LAB, capture_output=True, text=True, check=True).stdout)["summary"]
    c1, c2 = cj[0]["cost_per_attempt_usd"], cj[1]["cost_per_attempt_usd"]
    p1, p2 = cmp_json["a_pass_rate"], cmp_json["b_pass_rate"]
    R = c1
    print(f"  GATE-05：v2 $/attempt {c2:.6f} ÷ pass rate B {p2:.4f} = {c2 / p2:.6f}；R＝v1 $/attempt {R:.6f}；2×R {2 * R:.6f}；"
          f"v2 每次成功 ÷ R = {c2 / p2 / R:.3f}")
    print(f"           對照：v1 $/attempt {c1:.6f} ÷ pass rate A {p1:.4f} = {c1 / p1:.6f}")
    print(f"           只看確定性檢查（cost.py 的 $/success(model)）：v1 {cj[0]['model_cost_per_success_usd']:.6f}、"
          f"v2 {cj[1]['model_cost_per_success_usd']:.6f}")
    for lab_, c, p in (("v1", c1, p1), ("v2", c2, p2)):
        f = 1 - p
        print(f"           Ch 9 公式 (c + r·f) ÷ (1 − f)，r＝$0.50（假設）：{lab_} c {c:.6f}、f {f:.4f} → {(c + 0.5 * f) / (1 - f):.4f}")
    for v in RUNS:
        dur = [r["duration_ms"] for r in jl(f"{RUNS[v][0]}/results.jsonl") if r.get("duration_ms")]
        print(f"  GATE-06：{v} duration_ms {len(dur)} 筆；p95 線性內插 {pct(dur, 0.95):.1f} ms（cost.py 的算法）；"
              f"最近秩 {nearest_rank(dur, 0.95)} ms（MET-09 的算法）；p50 {pct(dur, 0.5):.1f} ms；最大 {max(dur)} ms")
    cal_json = json.loads(subprocess.run(["uv", "run", "python", "scripts/calibrate.py", "--labels",
                                          "labels/calib_pool_author_judged.jsonl", "--judge", "runs/judge_v2_on_calib",
                                          "--split", "labels/split.json", "--target", RUNS["v2"][1], "--json"],
                                         cwd=LAB, capture_output=True, text=True, check=True).stdout)
    for c in ("CR-J1", "CR-J3", "CR-J5"):
        t, e = cal_json[c]["test"], cal_json[c]["estimate"]
        neg = t["TN"] + t["FP"]
        print(f"  GATE-07/08：{c} test TPR {t['TPR']:.4f} TNR {t['TNR']:.4f} 負例 {neg}，TPR＋TNR−1＝{t['TPR'] + t['TNR'] - 1:.4f}；"
              f"v2 適用 {e['n_target']} 筆 observed {e['p_obs']:.4f} corrected {e['corrected']:.4f} "
              f"取較低者 {min(e['p_obs'], e['corrected']):.4f}；95% CI {e['ci95'][0]:.4f}～{e['ci95'][1]:.4f}")
    m = cmp_json["mcnemar"]
    print(f"  McNemar：A only {m['a_only']}、B only {m['b_only']}、exact p = {m['p_value']:.3e}")
    print(f"  diff 95% CI（以題為單位 bootstrap，seed 20261202，4000 次）：{cmp_json['diff_ci95'][0]:+.4f}～{cmp_json['diff_ci95'][1]:+.4f}；"
          f"點估計 {p2 - p1:+.4f}")

    print("\n[9] Ch 29 dev 健全性檢查 vs testset（確定性檢查含長度；dev 沒有評審）")
    dev = jl("runs/analysis_v2_devcheck/grades.jsonl")
    fix = {g["id"]: g for g in jl("runs/analysis_v2_devcheck_fix/grades.jsonl")}
    ids = [g["id"] for g in dev]
    gold = {r["id"]: r for r in jl("data/requests/analysis_100.jsonl")}
    grade.set_calendar(json.loads((LAB / "runs/analysis_v1/MANIFEST.json").read_text(encoding="utf-8"))["calendar"])
    v1res = {x["id"]: x for x in jl("runs/analysis_v1/results.jsonl")}
    v1_len = sum(grade.grade_one(v1res[i]["output"], gold[i]["gold"], True)["det_pass"] for i in ids)
    v1_nolen = sum(grade.grade_one(v1res[i]["output"], gold[i]["gold"], False)["det_pass"] for i in ids)
    r1 = sum(g["det_pass"] for g in dev)
    final = sum((fix[g["id"]] if g["id"] in fix else g)["det_pass"] for g in dev)
    print(f"  dev（analysis_100 裡 v1 被作者判不通過的 {len(ids)} 題，各跑 1 次，calendar_dense.json）：")
    print(f"    v1（runs/analysis_v1，在記憶體裡加長度檢查重評，不寫檔）{v1_len}/{len(ids)}（{v1_len / len(ids):.1%}）；不含長度 {v1_nolen}/{len(ids)}")
    print(f"    v2 第一版 {r1}/{len(ids)}（{r1 / len(ids):.1%}）；最後（{len(fix)} 題換成修正版）{final}/{len(ids)}（{final / len(ids):.1%}）")
    print(f"    差距：第一版 {r1 / len(ids) - v1_len / len(ids):+.1%}；最後 {final / len(ids) - v1_len / len(ids):+.1%}")
    t1 = sum(1 for g in jl("runs/testset_v1/grades.jsonl") if g["det_pass"])
    t2 = sum(1 for g in jl("runs/testset_v2/grades.jsonl") if g["det_pass"])
    print(f"  testset（50 題 × 3 次，calendar_testset.json）：v1 {t1}/150（{t1 / 150:.1%}）  v2 {t2}/150（{t2 / 150:.1%}）  差距 {(t2 - t1) / 150:+.1%}")
    print(f"  testset 含評審（一筆通過的完整定義）：v1 {p1:.1%}  v2 {p2:.1%}  差距 {p2 - p1:+.1%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
