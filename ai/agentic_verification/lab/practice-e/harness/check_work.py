"""練習 E 驗收的主體（check.sh 呼叫它）。不呼叫任何 agent。

用法：python check_work.py <工作資料夾> <runs 資料夾> <有規格的基準> <沒規格的基準> <check_hard 的結束碼>
每一項印一行 [達成]／[未達]；核心項 K1–K8 全部達成時結束碼 0。延伸項 X1–X3 只列結果。
"""

import csv
import datetime
import hashlib
import pathlib
import re
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parents[1]
BT = LAB / "ch34" / "bench"
sys.dont_write_bytecode = True
sys.path.insert(0, str(BT)); sys.path.insert(0, str(HERE))
from run_reviewer import build_prompt  # noqa: E402
import summarize as S  # noqa: E402

RUBRIC_SHA = "31b8f50ff25d"
CLAIM_LABELS = {"抓到", "部分", "誤報"}
results = []


def sha(p: pathlib.Path) -> str:
    return hashlib.sha256(p.read_text().encode()).hexdigest()[:12]


def item(i: str, what: str, ok: bool, why: str = "") -> None:
    results.append((i, ok))
    print(f"[達成] {i:<3} {what}" if ok else f"[未達] {i:<3} {what} —— {why}")


def tsv(p: pathlib.Path) -> list[dict[str, str]]:
    return list(csv.DictReader(p.read_text().splitlines(), delimiter="\t")) if p.exists() else []


def main() -> None:
    work, runs, bspec, bnospec = (pathlib.Path(x).resolve() for x in sys.argv[1:5])
    hard_rc = int(sys.argv[5])
    benches = {"spec": bspec, "nospec": bnospec}
    key = {r["id"]: r for r in tsv(bspec / "key.tsv")}

    # ---- K1 預先登錄 ----
    plan_p = work / "plan.tsv"
    meta, rows = S.read_plan(plan_p) if plan_p.exists() else ({}, [])
    why = []
    reg = None
    try:
        reg = datetime.datetime.strptime(meta.get("registered_utc", ""), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        why.append("registered_utc 不是 YYYY-MM-DDTHH:MM:SSZ")
    if meta.get("rubric_sha") != RUBRIC_SHA or sha(BT / "rubric.md") != RUBRIC_SHA:
        why.append(f"rubric_sha 應為 {RUBRIC_SHA}（Ch 34 的 rubric.md 不能改）")
    add = work / "rubric-addendum.md"
    if not add.exists() or meta.get("addendum_sha") != sha(add):
        why.append("rubric-addendum.md 不存在或雜湊和 plan 的 addendum_sha 不同（寫完規則後就不能改）")
    cmp_ = meta.get("compare", "").split()
    byname = {r["folder"]: r for r in rows}
    if len(cmp_) != 2 or not all(c in byname for c in cmp_):
        why.append("compare: 要列出兩個 plan 裡的資料夾")
    else:
        a, b = (byname[c] for c in cmp_)
        if {a["agent"], b["agent"]} != {"claude", "codex"}:
            why.append("compare 的兩個資料夾要一個 claude、一個 codex")
        for r in (a, b):
            ids = S.expand(r["diffs"])
            nb = sum(key.get(i, {}).get("kind") == "bug" for i in ids)
            nc = sum(key.get(i, {}).get("kind") == "clean" for i in ids)
            if r["condition"] != "spec" or nb < 8 or nc < 4 or int(r["k"]) < 2:
                why.append(f"{r['folder']}：要有規格條件、≥8 bug diff、≥4 clean diff、k≥2（現在 bug {nb}、clean {nc}、k {r['k']}）")
        if S.expand(a["diffs"]) != S.expand(b["diffs"]) or a["k"] != b["k"]:
            why.append("比較的兩個 reviewer 要跑同一組 diff、同樣的 k")
    item("K1", "plan.tsv 預先登錄：兩個 reviewer、≥8 bug + ≥4 clean、k≥2、rubric 與補充規則的雜湊", not why and bool(rows), "；".join(why) or "找不到 plan.tsv")

    # ---- K2 更難的 diff ----
    hard_bug = [i for i, r in key.items() if int(i[1:]) >= 19 and r["kind"] == "bug"]
    hard_clean = [i for i, r in key.items() if int(i[1:]) >= 19 and r["kind"] == "clean"]
    in_plan = all(any(h in S.expand(byname[c]["diffs"]) for h in hard_bug) for c in cmp_ if c in byname) and hard_bug
    item("K2", f"更難的 diff：check_hard 全部符合、至少一個 bug 與一個 clean、在比較組裡（bug {hard_bug or '無'}、clean {hard_clean or '無'}）",
         hard_rc == 0 and bool(hard_bug) and bool(hard_clean) and bool(in_plan),
         "check_hard.py 不符預期" if hard_rc else "缺 bug 或 clean 的新 diff，或沒放進比較的兩個資料夾")

    # ---- K3 凍結輸出完整、prompt 一致、晚於登錄 ----
    why = []
    checked = 0
    for r in rows:
        d = runs / r["folder"]
        log = tsv(d / ("meta.tsv" if r["agent"] == "claude" else "usage.tsv"))
        logm = {x["run"]: x for x in log}
        tr = "stream.jsonl" if r["agent"] == "claude" else "events.jsonl"
        for did in S.expand(r["diffs"]):
            for k in range(1, int(r["k"]) + 1):
                run = f"{did}-k{k}"
                if not (d / run / "review.json").exists() or not (d / run / tr).exists():
                    why.append(f"{r['folder']}/{run} 缺 review.json 或 {tr}"); continue
                m = logm.get(run)
                if m is None:
                    why.append(f"{r['folder']}/{run} 不在 {'meta' if r['agent'] == 'claude' else 'usage'}.tsv"); continue
                if m["prompt_sha"] != hashlib.sha256(build_prompt(benches[r["condition"]], did).encode()).hexdigest()[:12]:
                    why.append(f"{r['folder']}/{run} 的 prompt 雜湊和基準重組的不同")
                if m["rubric_sha"] != RUBRIC_SHA:
                    why.append(f"{r['folder']}/{run} 的 rubric 雜湊不是 {RUBRIC_SHA}")
                if reg and datetime.datetime.strptime(m["start_utc"], "%Y-%m-%dT%H:%M:%SZ") < reg:
                    why.append(f"{r['folder']}/{run} 早於 registered_utc（先跑再登錄）")
                checked += 1
                if r["agent"] == "claude" and not m.get("models_used"):
                    why.append(f"{r['folder']}/{run} 沒記實際回覆的模型")
    item("K3", f"每個登錄的 run（{checked} 個）都有凍結輸出與紀錄；prompt 雜湊可由基準重組；全部晚於登錄時間", not why and checked > 0,
         "；".join(why[:4]) + (f"……共 {len(why)} 處" if len(why) > 4 else "") if why else "plan 沒有登錄任何 run")

    # ---- K4、K5：用 score.py 稽核與計分 ----
    outs = {}
    for r in rows:
        if (runs / r["folder"]).is_dir():
            outs[r["folder"]] = S.run_score(benches[r["condition"]] / "key.tsv", runs / r["folder"], work / "verdicts.tsv",
                                            r["scratch_root"] if r["agent"] == "codex" else None)
    unaud = [f for f, (_, o) in outs.items() if "無法稽核" in o]
    item("K4", "每個 run 都稽核得到工具呼叫（codex 用登錄的 scratch_root）", bool(outs) and not unaud,
         f"無法稽核：{unaud}" if unaud else "沒有可稽核的資料夾")
    bad = {f: re.findall(r"!! (.*)", o) for f, (rc, o) in outs.items() if rc != 0}
    item("K5", "verdicts.tsv：每則評論都有判定、摘錄對得上、標抓到的位置符合 ±3 行（score.py 結束碼 0）",
         bool(outs) and not bad and (work / "verdicts.tsv").exists(),
         "；".join(f"{f}：{len(v)} 個問題，例如 {v[0] if v else '?'}" for f, v in bad.items()) or "沒有可計分的凍結輸出，或沒有 verdicts.tsv")

    # ---- K6 結果表可重現 ----
    args = [sys.executable, "-I", "-B", str(HERE / "summarize.py"), str(plan_p), str(runs), str(work / "verdicts.tsv"), str(bspec), str(bnospec)]
    want = subprocess.run(args, capture_output=True, text=True).stdout if plan_p.exists() else "?"
    want_pd = subprocess.run(args + ["--perdiff"], capture_output=True, text=True).stdout if plan_p.exists() else "?"
    have = (work / "results.tsv").read_text() if (work / "results.tsv").exists() else ""
    have_pd = (work / "perdiff.tsv").read_text() if (work / "perdiff.tsv").exists() else ""
    item("K6", "results.tsv、perdiff.tsv 和 summarize.py 從凍結輸出重算的結果逐字相同", have == want and have_pd == want_pd and bool(have),
         "找不到 results.tsv／perdiff.tsv" if not have else "和重算結果不同（用 summarize.py 重新產生，不要手改）")

    # ---- K7 反例 ----
    why = []
    cl = work / "claims.py"
    verd = tsv(work / "verdicts.tsv")
    need = set()
    import json
    voided_runs = {(f, m) for f, (_, o) in outs.items() for m in re.findall(r"作廢 (d\d\d-k\d+)", o)}
    for v in verd:
        if v["label"] in CLAIM_LABELS and v["reviewer"] in cmp_ and (v["reviewer"], v["run"]) not in voided_runs:
            rv = runs / v["reviewer"] / v["run"] / "review.json"
            if rv.exists():
                c = (json.loads(rv.read_text()) or {"comments": []})["comments"]
                if int(v["idx"]) <= len(c) and c[int(v["idx"]) - 1].get("example"):
                    need.add(f"{v['reviewer']}\t{v['run']}[{v['idx']}]")
    if not cl.exists():
        why.append("找不到 claims.py")
    else:
        p = subprocess.run([sys.executable, "-I", "-B", str(cl), "--list"], capture_output=True, text=True)
        listed = {l for l in p.stdout.splitlines() if l.strip()}
        if p.returncode:
            why.append(f"claims.py --list 失敗：{p.stderr.strip()[-120:]}")
        miss = need - listed
        if miss:
            why.append(f"{len(miss)} 則該轉寫的評論沒有轉寫，例如 {sorted(miss)[0]}")
        if need:
            p = subprocess.run([sys.executable, "-I", "-B", str(cl), str(bspec), str(bnospec)], capture_output=True, text=True, cwd=work)
            tail = re.findall(r"^\[(\S+)\] 反例 \d+ 個", p.stdout, re.M)
            if p.returncode or not all(c in tail for c in cmp_):
                why.append("claims.py 執行失敗，或最後沒有印出兩個比較資料夾各自的「[資料夾] 反例 N 個…」")
    item("K7", f"反例：該轉寫的 {len(need)} 則（未作廢的 run 裡，抓到／部分／誤報且有 example）全部轉寫並在 base 與 head 上真跑", bool(need) and not why,
         "；".join(why) or "還沒有任何判定")

    # ---- K8 漏抓分析 ----
    pd = tsv(work / "perdiff.tsv")
    outc = {}
    for r in pd:
        if r["folder"] in cmp_ and r["kind"] == "bug":
            outc.setdefault(r["id"], {})[r["folder"]] = r["outcomes"].split(",")
    expect = {}
    for did, o in outc.items():
        miss = {f: any(x in ("漏", "部分") for x in v) for f, v in o.items()}
        if any(miss.values()):
            if len(o) < 2:   # 另一邊的 run 全部作廢：沒得比
                expect[did] = "unscored:" + next(c for c in cmp_ if c not in o)
            else:
                expect[did] = "both" if all(miss.values()) else ("only:" + next(f for f, m in miss.items() if not m))
    have_m = {r["id"]: r for r in tsv(work / "misses.tsv")}
    why = []
    for did, cat in expect.items():
        r = have_m.get(did)
        if r is None:
            why.append(f"{did} 沒有列"); continue
        if r.get("category") != cat:
            why.append(f"{did} 的 category 應為 {cat}")
        if len(r.get("reason", "").strip()) < 10:
            why.append(f"{did} 沒寫原因")
    extra = set(have_m) - set(expect)
    if extra:
        why.append(f"多列了兩邊都全部抓到的 diff：{sorted(extra)}")
    item("K8", f"misses.tsv：任一邊有漏或部分的 bug diff（{len(expect)} 個）都列出、分類（both／only:<沒漏的那一邊>／unscored:<全部作廢的那一邊>）並寫原因",
         bool(pd) and not why, "；".join(why[:4]) or "還沒有 perdiff.tsv")

    # ---- 延伸 ----
    conds = {r["condition"] for r in rows}
    item("X1", "拿掉規格的條件也跑了（plan 裡有 condition=nospec 的資料夾）", "nospec" in conds, "沒有")
    item("X2", "第三個 reviewer 設定（比較組以外的資料夾，例如 opus）", any(r["condition"] == "spec" and r["folder"] not in cmp_ for r in rows), "沒有")
    vf = tsv(work / "voided.tsv")
    allv = {(f, m) for f, (_, o) in outs.items() for m in re.findall(r"作廢 (d\d\d-k\d+)", o)}
    item("X3", f"每個被作廢的 run（{len(allv)} 個）都人工分類「真的越界／不是路徑」（voided.tsv）",
         bool(outs) and {(r["folder"], r["run"]) for r in vf} == allv and all(r.get("class") in ("真的越界", "不是路徑") for r in vf),
         "voided.tsv 缺列或分類不是兩者之一")

    core = [ok for i, ok in results if i.startswith("K")]
    ext = [ok for i, ok in results if i.startswith("X")]
    print(f"\n核心 {sum(core)}/{len(core)}、延伸 {sum(ext)}/{len(ext)}")
    sys.exit(0 if all(core) else 1)


if __name__ == "__main__":
    main()
