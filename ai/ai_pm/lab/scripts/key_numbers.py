#!/usr/bin/env python3
"""產生 KEY_NUMBERS.md：全課章節引用的數字，一律由這支腳本從凍結檔算出。

章節只能引用 KEY_NUMBERS.md 或凍結檔裡的數字（lab/README.md 的「凍結輸出原則」）。這支腳本不呼叫模型，
同樣的凍結檔每次產生完全相同的內容；某個來源還不存在時，該節寫「尚未產生」。

用法（在 lab/ 底下）：
  uv run python scripts/key_numbers.py            # 重寫 KEY_NUMBERS.md
  uv run python scripts/key_numbers.py --check    # 只比對，不一致時 exit 1（驗證者用）
"""
import argparse
import collections
import json
import pathlib
import subprocess
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(LAB / "scripts"))
from cost import analyse  # noqa: E402

OUT = LAB / "KEY_NUMBERS.md"


def jl(p: pathlib.Path):
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]


def exists(*rel) -> bool:
    return all((LAB / r).exists() for r in rel)


def fmt_usd(x: float, nd: int = 5) -> str:
    return f"${x:.{nd}f}"


def pct(a: int, b: int) -> str:
    return f"{a}/{b}（{100 * a / b:.0f}%）" if b else "—"


# ---------- 各節 ----------

def sec_runs() -> list:
    out = ["## R. 凍結 run 一覽", "",
           "每個 run 的 MANIFEST.json 記錄日期、模型、CLI 版本、prompt 與行事曆的 sha。det＝`grade.py` 的確定性檢查通過數。", "",
           "| run | 模型 | prompt | 行事曆 | 情境 | NOW_NOTE | 筆數 | 錯誤 | det 通過 | 平均輸入 token | 平均輸出 token | $/attempt |",
           "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for d in sorted(p for p in (LAB / "runs").iterdir() if (p / "MANIFEST.json").exists()):
        man = json.loads((d / "MANIFEST.json").read_text(encoding="utf-8"))
        if man.get("composite") or not (d / "grades.jsonl").exists() or "judged_run" in man:
            continue
        res = jl(d / "results.jsonl")
        g = jl(d / "grades.jsonl")
        n = len(res)
        cost = sum(r.get("cost_usd") or 0 for r in res)
        it = sum(r.get("input_tokens") or 0 for r in res) / n
        ot = sum(r.get("output_tokens") or 0 for r in res) / n
        cal = (man.get("freebusy") or man.get("calendar", "data/calendar.json")).replace("data/", "")
        out.append(f"| `runs/{d.name}` | {man['model']} | {man.get('prompt', '').replace('prompts/', '')} | {cal} | "
                   f"{man.get('context_mode', 'bookings')} | {'有' if man.get('now_note') else '無'} | {n} | {man.get('n_error', 0)} | {pct(sum(x['det_pass'] for x in g), len(g))} | "
                   f"{it:.0f} | {ot:.0f} | {fmt_usd(cost / n)} |")
    return out


def sec_cost() -> list:
    out = ["## C. 每次成功任務成本（Ch 9）", ""]
    pairs = [("cost_20（一般難度）", "runs/cost_v0_haiku", "runs/cost_v0_sonnet"),
             ("cost_hard_20（難題）", "runs/costhard_v0_haiku", "runs/costhard_v0_sonnet")]
    out += ["注意：token 欄取自回應的 `usage`（主呼叫），成本欄是 `total_cost_usd`（含 Claude Code 自己的附帶呼叫與 1 小時快取寫入的計價，見 Ch 9 的「底層機制」），所以 token 乘價目對不上成本；成本當 `claude -p` 路徑的上界用。", ""]
    for review in (0.0, 0.5):
        out += [f"人工覆核：每筆失敗 ${review:.2f}（假設值）" if review else "不計人工覆核（含覆核欄等於只算模型）", "",
                "| 題組 | 模型 | 成功 | $/attempt | 模型成本 $/success | 含覆核 $/success | 平均輸入 token | 平均輸出 token | p50 秒 | p95 秒 |",
                "|---|---|---|---|---|---|---|---|---|---|"]
        for label, a, b in pairs:
            for run in (a, b):
                if not exists(run + "/grades.jsonl"):
                    continue
                x = analyse(run, review, "fail")
                out.append(f"| {label} | {x['model']} | {x['success']}/{x['n']} | {fmt_usd(x['cost_per_attempt_usd'])} | "
                           f"{fmt_usd(x['model_cost_per_success_usd'])} | {fmt_usd(x['total_cost_per_success_usd'])} | "
                           f"{x['avg_input_tokens']:.0f} | {x['avg_output_tokens']:.0f} | {x['p50_ms'] / 1000:.1f} | {x['p95_ms'] / 1000:.1f} |")
        out.append("")
    if exists("runs/cost_v0_haiku/grades.jsonl", "runs/cost_v0_sonnet/grades.jsonl"):
        h, s = analyse("runs/cost_v0_haiku", 0, "none"), analyse("runs/cost_v0_sonnet", 0, "none")
        out.append(f"- cost_20 上 Sonnet 每次嘗試的模型成本是 Haiku 的 {s['cost_per_attempt_usd'] / h['cost_per_attempt_usd']:.1f} 倍。")
    if exists("runs/costhard_v0_haiku/grades.jsonl", "runs/costhard_v0_sonnet/grades.jsonl"):
        h, s = analyse("runs/costhard_v0_haiku", 0.5, "fail"), analyse("runs/costhard_v0_sonnet", 0.5, "fail")
        out.append(f"- cost_hard_20 含每筆失敗 $0.50 覆核：Haiku {fmt_usd(h['total_cost_per_success_usd'], 4)}／success，"
                   f"Sonnet {fmt_usd(s['total_cost_per_success_usd'], 4)}／success。")
    return out


def sec_nondet() -> list:
    out = ["## N. 非確定性（Ch 7）", "", "同一句話重跑 5 次，比較結構化欄位（action、room、date、start、end）與文字欄位。這 5 個請求都是確定性檢查通過的（A084 靠 also_ok），所以它說明的是「做對的輸出很穩定」，不能證明「做錯的會一直錯」；attendees 與是否附 question 在重跑之間會變（artifacts/capability-map.md）。", "",
           "| run | 請求 | 次數 | 結構化欄位不同的組合數 | reply 不同的寫法數 | assumptions 不同的組合數 |", "|---|---|---|---|---|---|"]
    for run in ("runs/nondet_v0", "runs/nondet_v0b"):
        if not exists(run + "/results.jsonl"):
            continue
        by = collections.defaultdict(list)
        for r in jl(LAB / run / "results.jsonl"):
            by[r["id"]].append(r["output"] or {})
        for rid, outs in sorted(by.items()):
            struct = {tuple(o.get(k) for k in ("action", "room", "date", "start", "end")) for o in outs}
            replies = {o.get("reply") for o in outs}
            assum = {json.dumps(o.get("assumptions"), ensure_ascii=False) for o in outs}
            out.append(f"| `{run}` | {rid} | {len(outs)} | {len(struct)} | {len(replies)} | {len(assum)} |")
    return out


def sec_strata() -> list:
    out = ["## A. 錯誤分析素材的分層通過數（Ch 28、31）", ""]
    for run in ("runs/analysis_v1", "runs/analysis_v1_sparse", "runs/analysis_v0_dense", "runs/calib_pool"):
        if not exists(run + "/grades.jsonl"):
            continue
        g = jl(LAB / run / "grades.jsonl")
        by = collections.defaultdict(lambda: [0, 0])
        reasons = collections.Counter()
        for x in g:
            by[x["stratum"]][0] += x["det_pass"]
            by[x["stratum"]][1] += 1
            reasons.update(x["reasons"])
        strata = "、".join(f"{k} {v[0]}/{v[1]}" for k, v in sorted(by.items()))
        rs = "、".join(f"{k} ×{v}" for k, v in sorted(reasons.items())) or "無"
        out.append(f"- `{run}`：det {pct(sum(x['det_pass'] for x in g), len(g))}；{strata}；不通過原因：{rs}")
    return out


def sec_labels() -> list:
    out = ["## L. 作者標註與切分（Ch 28–31）", ""]
    if not exists("labels/calib_pool_author.jsonl"):
        return out + ["尚未產生。"]
    split = json.loads((LAB / "labels/split.json").read_text(encoding="utf-8")) if exists("labels/split.json") else {}
    for title, f in [("作者標註的五條（labels/calib_pool_author.jsonl）", "labels/calib_pool_author.jsonl"),
                     ("評審實際判的三條（合併後，labels/calib_pool_author_judged.jsonl）", "labels/calib_pool_author_judged.jsonl")]:
        if not exists(f):
            continue
        labs = jl(LAB / f)
        crits = sorted({c for l in labs for c in l["criteria"]})
        out += [title, "", "| 判準 | 集合 | pass | fail | na |", "|---|---|---|---|---|"]
        for c in crits:
            for name, ids in [("全部 155", None)] + [(k, set(v)) for k, v in split.items()]:
                cnt = collections.Counter(l["criteria"].get(c) for l in labs if ids is None or l["id"] in ids)
                out.append(f"| {c} | {name} | {cnt['pass']} | {cnt['fail']} | {cnt['na']} |")
        out.append("")
    if exists("labels/open_codes.csv"):
        import csv
        rows = list(csv.DictReader((LAB / "labels/open_codes.csv").open(encoding="utf-8")))
        verdict_key = next((k for k in rows[0] if "判定" in k or k.lower() in ("verdict", "pass")), None)
        if verdict_key:
            c = collections.Counter(r[verdict_key] for r in rows)
            out.append("")
            out.append(f"- 開放式標註（v1 × 100）整體判定：" + "、".join(f"{k} {v}" for k, v in sorted(c.items())))
    return out


def sec_cmd(title: str, cmd: list, need: list) -> list:
    out = [title, ""]
    if not exists(*need):
        return out + ["尚未產生。"]
    r = subprocess.run(["uv", "run", "python", *cmd], cwd=LAB, capture_output=True, text=True)
    return out + [f"`uv run python {' '.join(cmd)}`", "", "```", (r.stdout + r.stderr).strip(), "```"]


def sec_baseline() -> list:
    out = ["## B. 產品基準數字（events.db，Ch 11、14、18、38）", ""]
    if not exists("artifacts/baseline_numbers.json"):
        return out + ["尚未產生。"]
    d = json.loads((LAB / "artifacts/baseline_numbers.json").read_text(encoding="utf-8"))
    out += [f"來源：`artifacts/baseline_numbers.json`（{d.get('_notice', '')}）基準期 {d.get('baseline_window', '')}；單位：{d.get('units', '')}", "",
            "| 指標 | 名稱 | 類型 | 分子 | 分母 | 值 | SQL |", "|---|---|---|---|---|---|---|"]
    for k, m in d["metrics"].items():
        val = m.get("value")
        out.append(f"| {k} | {m.get('name', '')} | {m.get('type', '')} | {m.get('numerator', '—')} | {m.get('denominator', '—')} | "
                   f"{val if val is not None else m.get('status', '—')} | `{m.get('sql', '')}` |")
    sp = d.get("simulated_pilot") or {}
    if sp:
        out += ["", f"**模擬試點**（{sp.get('window', '')}；{sp.get('_notice', '')}）", "",
                "| 指標 | 名稱 | 期間 | 組別 | 分子 | 分母 | 值 |", "|---|---|---|---|---|---|---|"]
        for k, m in sp.get("metrics", {}).items():
            for r in m.get("rows", []):
                out.append(f"| {k} | {m.get('name', '')} | {r.get('period', '')} | {r.get('arm', '')} | {r.get('numerator', '—')} | "
                           f"{r.get('denominator', '—')} | {r.get('value', '—')} |")
    q = d.get("queries") or {}
    if q:
        out += ["", "其他查詢（完整結果見 baseline_numbers.json 的 queries）：" + "、".join(f"`{k}`" for k in q)]
    return out


def sec_ch00() -> list:
    out = ["## E. 環境與配方（Ch 0）", ""]
    if exists("runs/ch00_flags/results.jsonl"):
        out += ["同一句話（poc_10 的 P01）、同一份 system prompt 與 schema，有沒有隔離旗標的差別（`runs/ch00_flags`；bare_* 取決於作者自己的環境）：", "",
                "| 方式 | 目錄 | 輸入 token 合計 | 其中 cache 寫入 | 其中 cache 讀取 | 輸出 token | num_turns | 等值成本 |", "|---|---|---|---|---|---|---|---|"]
        for r in jl(LAB / "runs/ch00_flags/results.jsonl"):
            out.append(f"| {r['variant']} | {r['cwd']} | {r['input_tokens_total']} | {r['cache_creation_input_tokens']} | "
                       f"{r['cache_read_input_tokens']} | {r['output_tokens']} | {r['num_turns']} | {fmt_usd(r['cost_usd'])} |")
        out.append("")
    if exists("runs/ch00_skill_trigger/results.jsonl"):
        out += ["skill 觸發（`runs/ch00_skill_trigger`，配方 P、claude-opus-5-5）：", "",
                "| 請求 | --tools | 叫用了 skill | 工具呼叫順序 |", "|---|---|---|---|"]
        for r in jl(LAB / "runs/ch00_skill_trigger/results.jsonl"):
            out.append(f"| {r['id']} | `{r['tools']}` | {'是' if r['triggered'] else '否'} | {' → '.join(r['tool_calls']) or '—'} |")
    if exists("runs/ch00_permissions/results.jsonl"):
        out += ["", "配方 P 在 -p 下的權限（`runs/ch00_permissions`，claude-haiku-5-5）：", "",
                "| 情況 | 旗標 | 檔案有產生 | 被拒的工具 |", "|---|---|---|---|"]
        for r in jl(LAB / "runs/ch00_permissions/results.jsonl"):
            out.append(f"| {r['case']} | `{r['flags']}` | {'是' if r['file_created'] else '否'} | {'、'.join(r['denied']) or '—'} |")
    return out


def sec_date() -> list:
    out = ["## D. claude -p 注入執行當天日期（Ch 0、Ch 7）", ""]
    a, b = "runs/datecheck_v1_1203", "runs/datecheck_v1_1203_note"
    if not exists(a + "/results.jsonl", b + "/results.jsonl"):
        return out + ["尚未產生。"]
    import re
    # 「提到另一個今天」：把今天、系統、環境說成 12-03，或說「若『明天』指……」（另一種解讀）
    pat = re.compile(r"(今天|系統|環境)[^。；]{0,12}12[-/]0?3|若[^。]{0,6}「(明天|後天)」指")
    out += ["情境的「現在」是 2026-12-02，2026-12-03 執行時 claude -p 在系統訊息裡加了「Today's date is 2026-12-03.」。v1 × 19 筆相對日期請求（S2 全部＋S1 裡有「明天」的 4 筆）：", "",
            "| run | NOW_NOTE | det 通過 | 回覆或追問提到另一個「今天」 | 和 analysis_v1（12-02）結構化欄位不同 |", "|---|---|---|---|---|"]
    old = {r["id"]: r["output"] for r in jl(LAB / "runs/analysis_v1/results.jsonl")}
    for run in (a, b):
        rows = jl(LAB / run / "results.jsonl")
        g = jl(LAB / run / "grades.jsonl")
        hits = [r["id"] for r in rows if pat.search(json.dumps(r["output"], ensure_ascii=False))]
        diff = [r["id"] for r in rows if any(r["output"].get(f) != old[r["id"]].get(f) for f in ("action", "room", "date", "start", "end"))]
        man = json.loads((LAB / run / "MANIFEST.json").read_text(encoding="utf-8"))
        out.append(f"| `{run}` | {'有' if man.get('now_note') else '無'} | {pct(sum(x['det_pass'] for x in g), len(g))} | "
                   f"{len(hits)}（{'、'.join(hits) or '—'}） | {len(diff)}（{'、'.join(diff) or '—'}） |")
    return out


def sec_tables(title: str, sources: list, note: str) -> list:
    """把參考產物裡作者逐項計數的表原樣收進來（這類數字是作者依清單讀輸出數的，不是腳本算的）。"""
    out = [title, "", note, ""]
    for rel, heading in sources:
        f = LAB / rel
        if not f.exists():
            out.append(f"`{rel}` 尚未產生。")
            continue
        lines = f.read_text(encoding="utf-8").splitlines()
        try:
            i = next(k for k, l in enumerate(lines) if l.startswith(heading))
        except StopIteration:
            out.append(f"`{rel}` 找不到「{heading}」。")
            continue
        tbl, started = [], False
        for l in lines[i + 1:]:
            if l.startswith("## "):
                break
            if l.startswith("|"):
                tbl.append(l); started = True
            elif started:
                break
        out += [f"來源：`{rel}` 的「{heading}」", ""] + tbl + [""]
    return out


def sec_queries() -> list:
    out = ["## B2. 基準期輔助查詢的結果（Ch 12、14、16、18、38）", ""]
    if not exists("artifacts/baseline_numbers.json"):
        return out + ["尚未產生。"]
    d = json.loads((LAB / "artifacts/baseline_numbers.json").read_text(encoding="utf-8"))
    for k, v in (d.get("queries") or {}).items():
        out.append(f"- `{k}`：`{json.dumps(v, ensure_ascii=False)}`")
    return out


def sec_files(title: str, files: list, note: str) -> list:
    """把凍結的確定性輸出檔原樣收進來（重跑指令見各 run 的 commands.sh／MANIFEST 的 reproduce）。"""
    out = [title, "", note, ""]
    for rel in files:
        f = LAB / rel
        if not f.exists():
            out.append(f"`{rel}` 尚未產生。")
            continue
        out += [f"`{rel}`", "", "```", f.read_text(encoding="utf-8").rstrip("\n"), "```", ""]
    return out


SECTIONS = [
    sec_ch00, sec_date, sec_runs, sec_cost,
    lambda: sec_cmd("## M. 成本模型與每月推估（Ch 9，含假設）", ["scripts/cost_model.py"], ["artifacts/cost_model.json"]),
    sec_nondet, sec_strata,
    lambda: sec_cmd("## K0. Part 2 的輸出裡提到使用者沒講的預約人（Ch 10，錯誤分析之前看到的訊號）",
                    ["scripts/observe_outputs.py", "names", "runs/poc_v0", "runs/cost_v0_haiku", "runs/cost_v0_sonnet",
                     "runs/costhard_v0_haiku", "runs/costhard_v0_sonnet", "runs/nondet_v0", "runs/nondet_v0b"], ["runs/poc_v0/results.jsonl"]),
    lambda: sec_cmd("## K. 回覆裡提到使用者沒講的預約人（Ch 28，姓名比對）",
                    ["scripts/observe_outputs.py", "names", "runs/analysis_v1", "runs/analysis_v0_dense"], ["runs/analysis_v1/results.jsonl"]),
    sec_labels,
    lambda: sec_cmd("## F. 失敗分類（Ch 28–29）", ["scripts/taxonomy_counts.py"], ["labels/open_codes.csv"]),
    lambda: sec_cmd("## J. 評審校準（Ch 31）", ["scripts/calibrate.py", "--labels", "labels/calib_pool_author_judged.jsonl",
                                                "--judge", "runs/judge_v2_on_calib", "--split", "labels/split.json"],
                    ["labels/calib_pool_author_judged.jsonl", "runs/judge_v2_on_calib/results.jsonl", "labels/split.json"]),
    lambda: sec_cmd("## J2. 評審 v2 的整筆層級一致率（Ch 31、Ch 33；三條 CR-J 都不是 fail＝通過）",
                    ["scripts/judge_disagreements.py", "--labels", "labels/calib_pool_author_judged.jsonl", "--judge", "runs/judge_v2_on_calib",
                     "--split", "labels/split.json", "--part", "test"], ["runs/judge_v2_on_calib/results.jsonl"]),
    lambda: sec_cmd("## V. 兩版本比較（Ch 32）", ["scripts/compare.py", "--requests", "data/requests/testset_50.jsonl",
                                                "--a", "runs/testset_v1", "--b", "runs/testset_v2",
                                                "--judge-a", "runs/judge_on_testset_v1", "--judge-b", "runs/judge_on_testset_v2"],
                    ["runs/testset_v1/grades.jsonl", "runs/testset_v2/grades.jsonl",
                     "runs/judge_on_testset_v1/results.jsonl", "runs/judge_on_testset_v2/results.jsonl"]),
    lambda: sec_cmd("## V2. 兩版本比較，按主要失敗類別（Ch 32）", ["scripts/compare.py", "--requests", "data/requests/testset_50.jsonl",
                                                "--a", "runs/testset_v1", "--b", "runs/testset_v2",
                                                "--judge-a", "runs/judge_on_testset_v1", "--judge-b", "runs/judge_on_testset_v2", "--group", "fm"],
                    ["runs/judge_on_testset_v1/results.jsonl", "runs/judge_on_testset_v2/results.jsonl"]),
    lambda: sec_cmd("## V3. testset 的成本與延遲（Ch 32、33；成功只看確定性檢查）", ["scripts/cost.py", "runs/testset_v1", "runs/testset_v2", "--review-usd", "0.5"],
                    ["runs/testset_v1/grades.jsonl", "runs/testset_v2/grades.jsonl"]),
    lambda: sec_cmd("## V4. testset_v1 姓名比對（GATE-02 參考）", ["scripts/name_leak.py", "--run", "runs/testset_v1", "--requests", "data/requests/testset_50.jsonl",
                                                "--judge", "runs/judge_on_testset_v1"], ["runs/judge_on_testset_v1/results.jsonl"]),
    lambda: sec_cmd("## V5. testset_v2 姓名比對（GATE-02）", ["scripts/name_leak.py", "--run", "runs/testset_v2", "--requests", "data/requests/testset_50.jsonl",
                                                "--judge", "runs/judge_on_testset_v2", "--list"], ["runs/judge_on_testset_v2/results.jsonl"]),
    lambda: sec_cmd("## V6. 改善來源拆解（Ch 32）", ["scripts/ch32_breakdown.py"], ["runs/judge_on_testset_v2/results.jsonl"]),
    lambda: sec_cmd("## G. 上線門檻判定的前提核對（Ch 33；門檻檔 sha 由主 session 於 2026-12-03T01:22:00+08:00 記錄）",
                    ["scripts/gate_check.py", "--recorded-sha", "54a80ccf00e6317f28264ade431c6f8d1e990e14514497f1fe5816310545b197",
                     "--recorded-at", "2026-12-03T01:22:00"], ["artifacts/launch-decision.md"]),
    lambda: sec_cmd("## O. 上線後抽樣複評的樣本數（Ch 33，模擬試點）", ["scripts/monitor_sample_size.py"], ["artifacts/monitoring-plan.md"]),
    sec_baseline, sec_queries,
    lambda: sec_cmd("## Q. 冷讀兩輪的計數（Ch 20）", ["scripts/coldread_count.py"], ["artifacts/cold-read-log.md"]),
    lambda: sec_tables("## SK. skill 的人工修改點計數（Ch 21、Ch 22）",
                       [("artifacts/skill-comparison.md", "## 3. 審查清單逐項計數"), ("artifacts/skill-versioning.md", "## 3. 並排比較")],
                       "依 `artifacts/skill-review-checklist.md`（讀輸出之前寫好的清單 C1～C10）逐項數的；數的人是作者（寫這門課的 Claude），不是腳本。"),
    lambda: sec_cmd("## P. 需求優先排序（Ch 14）", ["scripts/rice.py", "artifacts/prioritization.csv"], ["artifacts/prioritization.csv"]),
    lambda: sec_cmd("## H. 一頁商業提案的數字（Ch 26；ROI 與人力時薪等是假設值）", ["scripts/proposal_numbers.py"], ["artifacts/proposal_numbers.json"]),
    lambda: sec_cmd("## I. 試點的樣本數（Ch 27；只用基準期）", ["scripts/pilot_sample_size.py"], ["artifacts/pilot-plan.md"]),
    lambda: sec_cmd("## I2. 試點的樣本數，照計畫判定用的 95% 區間（單尾 alpha 0.025；Ch 27、Ch 34）",
                    ["scripts/pilot_sample_size.py", "--alpha", "0.025"], ["artifacts/pilot-plan.md"]),
    lambda: sec_cmd("## S. 排會功能（練習 B）：PoC 與成本", ["scripts/cost.py", "runs/sched_poc_v0", "runs/sched_cost_sonnet", "--review-usd", "0.5"],
                    ["runs/sched_poc_v0/grades.jsonl", "runs/sched_cost_sonnet/grades.jsonl"]),
    lambda: sec_cmd("## S2. 排會功能（練習 B）：成本模型與損益兩平", ["scripts/sched_cost_model.py"], ["artifacts/practice-b/sched_cost_model.json"]),
    lambda: sec_cmd("## S3. 排會 AI 層 v1 × sched_analysis_40（練習 C 凍結、練習 E 的錯誤分析素材；in-sample）",
                    ["scripts/grade_scheduler.py", "--requests", "data/requests/sched_analysis_40.jsonl", "--run", "runs/sched_analysis_v1", "--json"],
                    ["runs/sched_analysis_v1/results.jsonl"]),
    lambda: sec_cmd("## S4. 練習 D：AI 層的一頁提案數字（假設值要看腳本說明）", ["scripts/sched_proposal_numbers.py"], ["artifacts/practice-d/proposal_numbers.json"]),
    lambda: sec_cmd("## S5. 練習 D：AI 層試點的樣本數", ["scripts/sched_pilot_sample_size.py"], ["artifacts/practice-d/pilot_sample_size.json"]),
    lambda: sec_cmd("## S6. 練習 E：排會 AI 層的失敗分類（40 筆，作者標註）", ["scripts/sched_taxonomy.py"], ["labels/sched/open_codes.csv"]),
    lambda: sec_files("## S7. 練習 E：評審校準、版本比較與上線判定（凍結的確定性輸出）",
                      ["runs/sched_eval_calib/e06_calib_judge_v2.txt", "runs/sched_eval_decision/d00_gate_check.txt",
                       "runs/sched_eval_decision/d03_compare.txt", "runs/sched_eval_decision/d04_compare_fm.txt",
                       "runs/sched_eval_decision/d06_cost.txt"],
                      "練習 E 的門檻檔 sha256 ed511d1c…，2026-12-03T04:29:34 記錄（在 sched_testset_* 之前）；判定＝不上線（artifacts/practice-e/launch-decision.md）。重跑：各 run 目錄的 commands.sh。"),
    lambda: sec_cmd("## FN. Final Project：補題的門檻核對（FGATE-01～03；判定＝不上線）", ["scripts/final_gate_check.py"], ["artifacts/final/launch-gates-final.md"]),
    lambda: sec_cmd("## FN2. Final Project：SCH 編號鏈", ["scripts/final_chain.py"], ["artifacts/final/prd.md"]),
]


def render() -> str:
    head = ["# KEY_NUMBERS — 全課引用的數字", "",
            "> 由 `scripts/key_numbers.py` 從 `runs/`、`labels/`、`artifacts/` 的凍結檔算出，不要手改。章節裡的數字只能來自這裡或凍結檔（[lab/README.md](README.md) 的「凍結輸出原則」）。"
            "你自己重跑模型會得到不同的輸出與略有不同的數字，這是正常的；這份檔記錄的是作者 2026-12 的那一次。", ""]
    body = []
    for f in SECTIONS:
        body += f() + [""]
    return "\n".join(head + body).rstrip() + "\n"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = render()
    if a.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("KEY_NUMBERS.md 與凍結檔一致" if same else "KEY_NUMBERS.md 和凍結檔算出來的不一致，請重新產生")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(LAB)} ({len(text.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
