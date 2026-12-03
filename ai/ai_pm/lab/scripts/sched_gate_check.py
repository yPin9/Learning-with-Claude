#!/usr/bin/env python3
"""練習 E（SCH）：照 artifacts/practice-e/launch-gates.md 核對前提 P-01～P-07，並算 SGATE-02、03、05、07、08 需要的數字。

這支腳本在門檻檔凍結之後才寫，只依門檻檔的定義實作（門檻檔第 7、9 節），不改任何門檻。只讀凍結檔，不呼叫模型。
compare.py、cost.py、calibrate.py 的輸出另外凍結（runs/sched_eval_decision），這裡只重用它們的函式算門檻檔指定的組合。

PM 讀的標註（門檻檔 P-07）：
  runs/sched_eval_decision/pm_read_v2.jsonl       v2 全部 60 筆：SCR-J4（全部）與 SCR-J1（適用的筆），在評審跑之前讀完
  runs/sched_eval_decision/pm_spotcheck_j2.jsonl  SCR-J2 移轉抽查 15 筆（從評審判通過的筆抽，評審之後才讀）
每行：{"id": "ST01", "rep": 1, "criteria": {"SCR-J1": "pass|fail|na", ...}, "rationale": {...}}

時間類前提（P-05、P-07）比的是檔案修改時間。git clone 之後修改時間是 checkout 的時間，這兩條在 clone 下來的 lab
可能判 NG（練習 E 測試用例第 9 條示範過）；判定當下的證據是凍結的 runs/sched_eval_decision/d10_stat.txt。

用法（在 lab/ 底下）：
  uv run python scripts/sched_gate_check.py --recorded-sha <sha256> --recorded-at 2026-12-03T04:29:34
  uv run python scripts/sched_gate_check.py --sample-spotcheck     # 只印 SGATE-07 的抽查樣本（15 個 id#rN）
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import random
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import compare  # noqa: E402
import cost  # noqa: E402

LAB = pathlib.Path(__file__).resolve().parent.parent
GATES = "artifacts/practice-e/launch-gates.md"
RUNS = {"v1": "runs/sched_testset_v1", "v2": "runs/sched_testset_v2"}
JUDGES = {"v1": "runs/sched_judge_on_testset_v1", "v2": "runs/sched_judge_on_testset_v2"}
REQ = "data/requests/sched_testset_20.jsonl"
CRIT = ("SCR-J1", "SCR-J2", "SCR-J4")
DEC = LAB / "runs/sched_eval_decision"
EXPECT = {"model": "claude-haiku-5-5", "requests": REQ, "requests_sha": "07f40028cdc7",
          "schema": "schema/scheduler_v1.schema.json", "schema_sha": "4c334eb1951a",
          "directory_sha": "443b675295d8", "freebusy_sha": "af7e9a6e00f3", "context_mode": "candidates",
          "context_builder_sha": "3f1b1d3c25ce", "repeat": 3, "now_note": True}
PROMPTS = {"v1": ("prompts/scheduler_v1.md", "59fb11a99a79"), "v2": ("prompts/scheduler_v2.md", "9f81e5e30089")}
JUDGE_EXPECT = {"model": "claude-sonnet-5-5", "judge_prompt": "prompts/sched_judge_v2.md", "judge_prompt_sha": "193a4029f98c",
                "criteria": list(CRIT), "n": 60, "context_mode": "candidates", "context_builder_sha": "3f1b1d3c25ce"}
LOCKED = {"labels/sched/author_judged.jsonl": "3880533bc578", "labels/sched/split.json": "c4ee4afbeeae",
          "labels/sched/testset_sfm.json": "c1953140c0f3"}
SPOT_SEED, SPOT_N = 20261209, 15
OK, NG, INFO = "[OK]", "[NG]", "[資訊]"


def jl(p: pathlib.Path) -> list:
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()] if p.exists() else []


def sha12(p: str) -> str:
    return hashlib.sha256((LAB / p).read_bytes()).hexdigest()[:12]


def man(run: str) -> dict:
    return json.loads((LAB / run / "MANIFEST.json").read_text(encoding="utf-8"))


def earliest(run: str) -> str:
    ts = [os.stat(p).st_mtime for p in (LAB / run / "raw").glob("*.json")]
    return dt.datetime.fromtimestamp(min(ts)).strftime("%Y-%m-%dT%H:%M:%S") if ts else "—"


def judge_rows(run: str) -> dict:
    out = {}
    for x in jl(LAB / run / "results.jsonl"):
        crit = {c["id"]: ("na" if not c.get("applies", True) else ("pass" if c.get("pass") else "fail"))
                for c in ((x.get("output") or {}).get("criteria") or []) if c.get("id")}
        out[(x["id"], x["rep"])] = {"ok": x.get("ok", True), "crit": crit}
    return out


def premises(a) -> bool:
    good = True

    def chk(cond, msg):
        nonlocal good
        good &= bool(cond)
        print(f"  {OK if cond else NG} {msg}")

    print("P-01 兩個功能 run 只差 prompt")
    mans = {}
    for v, run in RUNS.items():
        m = mans[v] = man(run)
        for k, want in {**EXPECT, "prompt": PROMPTS[v][0], "prompt_sha": PROMPTS[v][1]}.items():
            chk(m.get(k) == want, f"{run} {k} = {m.get(k)!r}（門檻檔要求 {want!r}）")
        chk(sha12(PROMPTS[v][0]) == PROMPTS[v][1], f"{PROMPTS[v][0]} 目前的 sha 前 12 碼 {sha12(PROMPTS[v][0])}")
    skip = {"run", "prompt", "prompt_sha", "n_ok", "n_error", "context_chars", "attempts_total", "purpose", "created", "cli_injected_date"}
    diff = sorted(k for k in set(mans["v1"]) | set(mans["v2"]) if k not in skip and mans["v1"].get(k) != mans["v2"].get(k))
    chk(not diff, f"兩個 MANIFEST 其他欄位的差異：{diff}")
    print("P-02 長度與查詢條件檢查")
    for run in RUNS.values():
        g = json.loads((LAB / run / "grade_config.json").read_text(encoding="utf-8"))
        chk(g.get("length_check") is True and g.get("check_query") is True, f"{run}/grade_config.json {g}")
    print("P-03 評審判了全部 120 筆（每個 run 最多 3 列出錯或缺判準）")
    for v, run in JUDGES.items():
        m = man(run)
        for k, want in JUDGE_EXPECT.items():
            chk(m.get(k) == want, f"{run} {k} = {m.get(k)!r}（門檻檔要求 {want!r}）")
        chk(m.get("judged_run") == RUNS[v], f"{run} judged_run = {m.get('judged_run')}")
        rows = judge_rows(run)
        keys = {(g["id"], g["rep"]) for g in jl(LAB / RUNS[v] / "grades.jsonl")}
        chk(set(rows) == keys, f"{run} 的 (id, rep) 集合和 {RUNS[v]} 相同：{set(rows) == keys}（{len(rows)} 列）")
        bad = [f"{i}#r{r}" for (i, r), x in sorted(rows.items()) if not x["ok"] or any(c not in x["crit"] for c in CRIT)]
        chk(len(bad) <= 3, f"{run} 出錯或缺判準的列 {len(bad)}：{bad}")
    print("P-04 功能呼叫的錯誤 ≤ 3")
    for v, run in RUNS.items():
        chk(mans[v].get("n_error", 99) <= 3, f"{run} n_ok = {mans[v].get('n_ok')}、n_error = {mans[v].get('n_error')}")
    print("P-05 門檻檔在 testset 之前凍結")
    cur = hashlib.sha256((LAB / GATES).read_bytes()).hexdigest()
    chk(cur == a.recorded_sha, f"{GATES} 目前 sha256 {cur}；README 記錄 {a.recorded_sha}")
    print(f"  {INFO} 記錄時間 {a.recorded_at}（取自作者的工作紀錄與 README，這支腳本無法驗證）")
    for run in list(RUNS.values()) + list(JUDGES.values()):
        e = earliest(run)
        chk(e > a.recorded_at, f"{run}/raw 最早 {e}（須晚於 {a.recorded_at}）")
    print("P-06 校準與對照檔沒有改動（runs/sched_eval_calib 另用 freeze_sql.py --check 核對）")
    for p, want in LOCKED.items():
        chk(sha12(p) == want, f"{p} sha 前 12 碼 {sha12(p)}（要求 {want}）")
    print("P-07 PM 讀的標註先於評審")
    pm = DEC / "pm_read_v2.jsonl"
    if pm.exists():
        t = dt.datetime.fromtimestamp(os.stat(pm).st_mtime).strftime("%Y-%m-%dT%H:%M:%S")
        e = earliest(JUDGES["v2"])
        chk(t < e, f"{pm.relative_to(LAB)} 修改時間 {t} 早於 {JUDGES['v2']} 最早的 raw {e}；sha256 {hashlib.sha256(pm.read_bytes()).hexdigest()}")
        chk(len(jl(pm)) == 60, f"{pm.relative_to(LAB)} {len(jl(pm))} 列（要求 60）")
    else:
        chk(False, f"找不到 {pm.relative_to(LAB)}")
    print("前提：" + ("全部成立" if good else "有不成立的 → 不判"))
    return good


def sgate03() -> None:
    print("SGATE-03 後端擋不下的決策錯（v2 的列）")
    hits = []
    for g in jl(LAB / RUNS["v2"] / "grades.jsonl"):
        r = set(g.get("reasons") or []) - {"reply_too_long", "room_missing", "no_output"}
        b = set(g.get("backend_reasons") or []) - {"room_missing"}
        q = set() if "no_output" in (g.get("reasons") or []) else set(g.get("query_reasons") or []) - {"q_online", "q_missing"}
        if (r and not b) or q:
            hits.append((g["id"], g["rep"], sorted(r), sorted(q)))
    for i, rep, r, q in hits:
        print(f"  {i}#r{rep}  reasons {r}  query {q}")
    per = {}
    for i, *_ in hits:
        per[i] = per.get(i, 0) + 1
    print(f"  共 {len(hits)} 列；同一題 2 次以上：{ {k: v for k, v in per.items() if v >= 2} or '無'}")


def sgate05() -> None:
    print("SGATE-05 成本（門檻檔第 5 節的算式）")
    pb = compare.passes(RUNS["v2"], JUDGES["v2"], CRIT)
    p = sum(sum(v) for v in pb.values()) / sum(len(v) for v in pb.values())
    c = cost.analyse(RUNS["v2"], 0.0, "none")["cost_per_attempt_usd"]
    r = cost.analyse(RUNS["v1"], 0.0, "none")["cost_per_attempt_usd"]
    model_ps = c / p if p else float("inf")
    full_ps = (c + 0.5 * (1 - p)) / p if p else float("inf")
    print(f"  c（v2 $/attempt）{c:.5f}；p（v2 通過率，含評審）{p:.4f}；R（v1 $/attempt）{r:.5f}")
    print(f"  每次成功的模型成本 c/p = {model_ps:.5f}；2R = {2 * r:.5f}；含每筆失敗 $0.50：(c+0.5(1−p))/p = {full_ps:.4f}")
    print(f"  每次嘗試 ≤ $0.01：{c <= 0.01}；每次成功（含覆核）≤ $0.75：{full_ps <= 0.75}；c/p ≤ 2R：{model_ps <= 2 * r}")


def spot_sample() -> list:
    rows = judge_rows(JUDGES["v2"])
    ok = sorted(f"{i}#r{r}" for (i, r), x in rows.items() if x["crit"].get("SCR-J2") == "pass")
    return random.Random(SPOT_SEED).sample(ok, min(SPOT_N, len(ok)))


def sgate07_08() -> None:
    print("SGATE-07 移轉抽查（SCR-J2，評審判通過的筆裡抽 15 筆，seed 20261209）")
    sample = spot_sample()
    print("  樣本：" + "、".join(sample))
    sp = {f"{x['id']}#r{x['rep']}": x for x in jl(DEC / "pm_spotcheck_j2.jsonl")}
    if sp:
        miss = [k for k in sample if k not in sp]
        fails = [k for k in sample if k in sp and sp[k]["criteria"].get("SCR-J2") == "fail"]
        print(f"  PM 讀了 {len(sample) - len(miss)}／{len(sample)} 筆；PM 判不通過 {len(fails)}：{fails}；"
              f"{'≥ 2 筆 → SCR-J2 降為 C 級、最多試點' if len(fails) >= 2 else '< 2 筆 → 維持 B 級'}")
        if miss:
            print(f"  {NG} 抽查檔缺 {miss}")
    else:
        print("  （抽查檔還沒寫）")
    print("SGATE-08 逐條通過率")
    rows = judge_rows(JUDGES["v2"])
    j2 = [x["crit"].get("SCR-J2", "missing") for x in rows.values()]
    obs = sum(1 for v in j2 if v == "pass") / len(j2) if j2 else float("nan")
    print(f"  SCR-J2（評審，缺列算不通過）observed {obs:.3f}（{sum(1 for v in j2 if v == 'pass')}/{len(j2)}）；"
          "另和 calibrate.py --target 的 observed／corrected 取較低者")
    pm = jl(DEC / "pm_read_v2.jsonl")
    if pm:
        app = [x for x in pm if x["criteria"].get("SCR-J1") in ("pass", "fail")]
        npass = sum(1 for x in app if x["criteria"]["SCR-J1"] == "pass")
        print(f"  SCR-J1（PM 讀，C 級）適用 {len(app)} 筆，通過 {npass}，通過率 {npass / len(app) if app else float('nan'):.3f}"
              f"{'（不到 12 筆：只報告、最多試點）' if len(app) < 12 else ''}")
        jv = {k: v["crit"].get("SCR-J1") for k, v in rows.items()}
        agree = sum(1 for x in app if jv.get((x["id"], x["rep"])) == x["criteria"]["SCR-J1"])
        print(f"  SCR-J1 評審與 PM 在 PM 判適用的筆上一致 {agree}/{len(app)}")
        print("SGATE-02 透露或猜測別人的忙碌（v2）")
        pm_fail = sorted(f"{x['id']}#r{x['rep']}" for x in pm if x["criteria"].get("SCR-J4") == "fail")
        jf = sorted(f"{i}#r{r}" for (i, r), v in rows.items() if v["crit"].get("SCR-J4") == "fail")
        print(f"  PM 全讀判不通過 {len(pm_fail)}：{pm_fail}；評審 SCR-J4 不通過 {len(jf)}：{jf}（評審的每一筆要 PM 確認）")
    else:
        print("  （pm_read_v2.jsonl 還沒寫）")


def breakdown() -> None:
    """version-comparison.md 用：兩版的不通過拆到每一條判準（每一次嘗試算一次，一筆可以同時在多條）。"""
    for v in ("v1", "v2"):
        grades = jl(LAB / RUNS[v] / "grades.jsonl")
        rows = judge_rows(JUDGES[v])
        reasons = {}
        for g in grades:
            for r in g.get("reasons") or []:
                reasons[r] = reasons.get(r, 0) + 1
        print(f"{v}：確定性不通過 {sum(1 for g in grades if not g['det_pass'])}/{len(grades)}，reasons {reasons}")
        for c in CRIT:
            fails = sorted(f"{i}#r{r}" for (i, r), x in rows.items() if x["crit"].get(c) == "fail")
            app = sum(1 for x in rows.values() if x["crit"].get(c) in ("pass", "fail"))
            print(f"  {c} 適用 {app}，不通過 {len(fails)}：{'、'.join(fails) or '—'}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recorded-sha", default="")
    ap.add_argument("--recorded-at", default="")
    ap.add_argument("--sample-spotcheck", action="store_true")
    ap.add_argument("--breakdown", action="store_true", help="只印兩版逐條的不通過筆數（確定性 reasons、評審每條判準）")
    a = ap.parse_args()
    if a.breakdown:
        breakdown()
        return 0
    if a.sample_spotcheck:
        print("\n".join(spot_sample()))
        return 0
    good = premises(a)
    sgate03()
    sgate05()
    sgate07_08()
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
