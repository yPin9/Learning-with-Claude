#!/usr/bin/env python3
"""上線門檻的前提核對（artifacts/launch-gates.md 第 3 節 P-01～P-07）：只讀凍結檔，不呼叫模型、不寫檔。

用法（在 lab/ 底下）：
  uv run python scripts/gate_check.py --recorded-sha 54a80ccf00e6317f28264ade431c6f8d1e990e14514497f1fe5816310545b197 \
      --recorded-at 2026-12-03T01:22:00

- P-01～P-04：逐欄比對四個 run 的 MANIFEST.json，並重算 prompt、請求、行事曆、評審 prompt 的 sha256（取前 12 碼和 MANIFEST 比）。
- P-03 另外逐列檢查 results.jsonl：每一列 ok、三條 CR-J 都在、(id, rep) 不重複、筆數等於 150。
- P-05 由 `scripts/name_leak.py` 的輸出確認（這支只檢查 testset_v2 的 (id, rep) 是否 150 個不重複的鍵）。
- P-06：門檻檔目前的 sha256 和 --recorded-sha 比；四個 run 的 raw/ 最早修改時間和 --recorded-at 比。
  檔案修改時間只在作者的機器上有意義：git clone 之後 mtime 會變成 checkout 的時間，這一段在別台機器上重跑不會相同。
- P-07：重跑 calibrate.py（不帶 --target），把 test 列和 KEY_NUMBERS.md 的 J 節、artifacts/judge-calibration.md 第 5 節逐字比對；
  並印出 labels 的 sha256 與 runs/judge_v2_on_calib/raw 的修改時間範圍。
- 另外印 GATE-06 的最少樣本：兩個功能 run 有 duration_ms 的筆數。
每一條印 OK 或 NG；任何一條 NG，exit code 1。
"""
import argparse
import datetime as dt
import hashlib
import json
import pathlib
import re
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
GATES = "artifacts/launch-gates.md"
EXPECT_COMMON = {"model": "claude-haiku-5-5", "requests": "data/requests/testset_50.jsonl", "requests_sha": "8050e4b65499",
                 "calendar": "data/calendar_testset.json", "calendar_sha": "c05faf15e99c", "repeat": 3, "now_note": True}
EXPECT = {
    "runs/testset_v1": {"prompt": "prompts/booking_v1.md", "prompt_sha": "ef38bea2218a", "context_mode": "bookings"},
    "runs/testset_v2": {"prompt": "prompts/booking_v2.md", "prompt_sha": "952c965f020b", "context_mode": "free_slots"},
}
JUDGES = {"runs/judge_on_testset_v1": "runs/testset_v1", "runs/judge_on_testset_v2": "runs/testset_v2"}
EXPECT_JUDGE = {"model": "claude-sonnet-5-5", "judge_prompt": "prompts/judge_v2.md", "judge_prompt_sha": "2746617a74d8",
                "criteria": ["CR-J1", "CR-J3", "CR-J5"], "n": 150, "n_error": 0}
LABELS_SHA = "d44a298d56e7"


def sha(rel: str) -> str:
    return hashlib.sha256((LAB / rel).read_bytes()).hexdigest()


def jl(rel: str):
    return [json.loads(l) for l in (LAB / rel).read_text(encoding="utf-8").splitlines() if l.strip()]


def mtime(p: pathlib.Path) -> str:
    return dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%dT%H:%M:%S")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--recorded-sha", required=True)
    ap.add_argument("--recorded-at", required=True, help="主 session 記錄 sha 的時間（台北時間，YYYY-MM-DDTHH:MM:SS）")
    a = ap.parse_args()
    ng = []

    def check(tag: str, ok: bool, msg: str):
        print(f"  [{'OK' if ok else 'NG'}] {msg}")
        if not ok:
            ng.append(tag)

    print("P-01 兩個功能 run 的設定相同、只差 prompt 與情境")
    for run, exp in EXPECT.items():
        man = json.loads((LAB / run / "MANIFEST.json").read_text(encoding="utf-8"))
        for k, v in {**EXPECT_COMMON, **exp}.items():
            check("P-01", man.get(k) == v, f"{run} MANIFEST {k} = {man.get(k)!r}（門檻檔要求 {v!r}）")
        for f_key, s_key in (("prompt", "prompt_sha"), ("requests", "requests_sha"), ("calendar", "calendar_sha")):
            actual = sha(man[f_key])[:12]
            check("P-01", actual == man[s_key], f"{run} {man[f_key]} 目前的 sha256 前 12 碼 {actual}，MANIFEST 記 {man[s_key]}")
    m1, m2 = (json.loads((LAB / r / "MANIFEST.json").read_text(encoding="utf-8")) for r in EXPECT)
    diff = sorted(k for k in set(m1) | set(m2) if k != "run" and m1.get(k) != m2.get(k))
    check("P-01", set(diff) <= {"prompt", "prompt_sha", "context_mode"}, f"兩個 MANIFEST 不同的欄位（run 以外）：{diff}")

    print("P-02 兩個 run 都用長度檢查評分")
    for run in EXPECT:
        p = LAB / run / "grade_config.json"
        cfg = json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
        check("P-02", cfg.get("length_check") is True, f"{run}/grade_config.json length_check = {cfg.get('length_check')!r}")

    print("P-03 評審判了全部 300 筆，沒有漏")
    for jr, fr in JUDGES.items():
        man = json.loads((LAB / jr / "MANIFEST.json").read_text(encoding="utf-8"))
        for k, v in EXPECT_JUDGE.items():
            check("P-03", man.get(k) == v, f"{jr} MANIFEST {k} = {man.get(k)!r}（門檻檔要求 {v!r}）")
        check("P-03", man.get("judged_run") == fr, f"{jr} MANIFEST judged_run = {man.get('judged_run')!r}")
        actual = sha(man["judge_prompt"])[:12]
        check("P-03", actual == man["judge_prompt_sha"], f"{man['judge_prompt']} 目前的 sha256 前 12 碼 {actual}")
        rows = jl(f"{jr}/results.jsonl")
        keys = {(x["id"], x.get("rep")) for x in rows}
        fkeys = {(x["id"], x["rep"]) for x in jl(f"{fr}/results.jsonl")}
        full = sum(1 for x in rows if x.get("ok", True) and
                   {c.get("id") for c in ((x.get("output") or {}).get("criteria") or [])} >= set(EXPECT_JUDGE["criteria"]))
        check("P-03", len(rows) == 150 and len(keys) == 150 and keys == fkeys,
              f"{jr}/results.jsonl {len(rows)} 列、{len(keys)} 個不重複的 (id, rep)，和 {fr} 的鍵集合相同：{keys == fkeys}")
        check("P-03", full == 150, f"{jr}/results.jsonl ok 且三條 CR-J 都在的列：{full}/150")

    print("P-04 功能呼叫的錯誤不超過 7 筆")
    for run in EXPECT:
        man = json.loads((LAB / run / "MANIFEST.json").read_text(encoding="utf-8"))
        rows = jl(f"{run}/results.jsonl")
        bad = sum(1 for x in rows if not x.get("ok", True) or not x.get("output"))
        check("P-04", man.get("n_error", 99) <= 7 and man.get("n_ok") == 150,
              f"{run} MANIFEST n_ok = {man.get('n_ok')}、n_error = {man.get('n_error')}；results.jsonl 出錯或沒有輸出的列 {bad}")

    print("P-05 姓名比對以每一次嘗試為單位（筆數由 name_leak.py 印出；這裡只確認鍵）")
    rows = jl("runs/testset_v2/results.jsonl")
    keys = {f"{x['id']}#r{x.get('rep', 1)}" for x in rows}
    check("P-05", len(keys) == 150, f"runs/testset_v2 的 id#rN 鍵 {len(keys)} 個（name_leak.py 必須印「代理指標：150 筆」）")

    print("P-06 門檻檔在 testset 之前凍結")
    now_sha = sha(GATES)
    check("P-06", now_sha == a.recorded_sha, f"{GATES} 目前 sha256 {now_sha}；主 session 記錄 {a.recorded_sha}")
    print(f"  [資訊] {GATES} 修改時間 {mtime(LAB / GATES)}；主 session 記錄 sha 的時間 {a.recorded_at}（取自主 session 的工作紀錄，這支腳本無法驗證）")
    for run in ("runs/testset_v1", "runs/testset_v2", "runs/judge_on_testset_v1", "runs/judge_on_testset_v2"):
        ts = sorted(mtime(p) for p in (LAB / run / "raw").iterdir())
        check("P-06", ts[0] > a.recorded_at, f"{run}/raw 共 {len(ts)} 檔，最早 {ts[0]}、最晚 {ts[-1]}（最早須晚於 {a.recorded_at}）")

    print("P-07 校準數字沿用 Ch 31")
    lab_sha = sha("labels/calib_pool_author_judged.jsonl")
    check("P-07", lab_sha.startswith(LABELS_SHA), f"labels/calib_pool_author_judged.jsonl sha256 {lab_sha}")
    print(f"  [資訊] labels/split.json sha256 {sha('labels/split.json')}")
    ts = sorted(mtime(p) for p in (LAB / "runs/judge_v2_on_calib/raw").iterdir())
    print(f"  [資訊] runs/judge_v2_on_calib/raw 共 {len(ts)} 檔，修改時間 {ts[0]}～{ts[-1]}")
    out = subprocess.run(["uv", "run", "python", "scripts/calibrate.py", "--labels", "labels/calib_pool_author_judged.jsonl",
                          "--judge", "runs/judge_v2_on_calib", "--split", "labels/split.json"],
                         cwd=LAB, capture_output=True, text=True, check=True).stdout
    test_now = [l.strip() for l in out.splitlines() if l.strip().startswith("test ")]
    for src in ("KEY_NUMBERS.md", "artifacts/judge-calibration.md"):
        text = (LAB / src).read_text(encoding="utf-8")
        if src.startswith("artifacts"):
            blks = re.findall(r"```text\n(CR-J1\n.*?)```", text, re.S)
            blk_text = blks[1] if len(blks) > 1 else ""  # 第 5 節是評審 v2（第一個區塊是第 3 節的評審 v1）
        else:
            blk = re.search(r"## J\..*?```\n(.*?)```", text, re.S)
            blk_text = blk.group(1) if blk else ""
        test_doc = [l.strip() for l in blk_text.splitlines() if l.strip().startswith("test ")]
        check("P-07", test_doc == test_now and len(test_now) == 3, f"calibrate.py 的 3 條 test 列和 {src} 的評審 v2 區塊逐字相同：{test_doc == test_now}")
    for l in test_now:
        print(f"    {l}")

    print("GATE-06 最少樣本：有 duration_ms 的呼叫")
    for run in EXPECT:
        rows = jl(f"{run}/results.jsonl")
        n = sum(1 for r in rows if r.get("duration_ms"))
        print(f"  {run}: {n}/{len(rows)}")

    print(f"\n前提：{'全部成立' if not ng else '不成立：' + ', '.join(sorted(set(ng)))}")
    return 1 if ng else 0


if __name__ == "__main__":
    sys.exit(main())
