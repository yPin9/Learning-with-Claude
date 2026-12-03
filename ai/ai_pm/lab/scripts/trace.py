#!/usr/bin/env python3
"""編號鏈（ID chain）檢查。每一環一個子命令；目前有：

  cite  主題表或洞察卡的引用核對，對照（去識別後的）回饋 CSV：
        (a) 引用的 FB 編號都存在
        (b) 每句「原句」逐字出現在它標的那一則 FB 的 text 裡
        (c) 「則數」等於「支持」列出的不重複 FB 數
        (d) 只有一則支持的列要在則數欄標「單則」

用法（在 lab/ 底下）：
  uv run python scripts/trace.py cite artifacts/themes.md --csv data/feedback/deid/batch1.csv
  uv run python scripts/trace.py cite artifacts/themes.md --csv data/feedback/deid/batch1.csv --json

約定格式：markdown 表格，表頭要有「支持」和「原句」兩欄（「則數」可省略，省略就不查 c）。
第一欄當作列名（TH-01、INS-01…）。一份檔案可以有好幾張表，沒有這兩欄的表會略過。

  | 主題 | 支持 | 則數 | 原句 | 需求句 |
  |---|---|---|---|---|
  | TH-01 … | FB-01、FB-03 | 2 | 「逐字引文」（FB-01）「另一句」（FB-03） | 使用者需要…，因為… |

- 每句引文用「」包起來，後面緊接（FB-nn）標出處；沒標出處算錯。
- 引文裡可以有「」（回饋原文常有會議標題或對話）：腳本以「」（FB-nn）」為一句的結尾往回切。
- 比對時忽略空白與換行（CSV 的 text 可能有換行，表格放不下換行）；除此之外一字不差才算逐字。
- 引文用「…」刪節、每一段都在原文裡：記 WARN（不算逐字，但不是捏造）。
- 「單則」寫在則數欄，例如「1（單則）」；表格沒有則數欄時寫在「狀態」欄。

狀態：FAIL 有任何一項 (a)–(d) 不過；WARN 有刪節引文、標了單則卻有多則支持、支持欄重複列同一則；
有任何 FAIL 就 exit 1。

  metrics  指標字典 ↔ 事件規格 ↔ events.db 的核對（實作在 scripts/trace_metrics.py，檢查項目見那裡的說明）：
        MET 引用的 EVT 都存在且雙向對得上、每支指標 SQL 跑得出數字、字典寫的基準值和 SQL 一致、
        events.md 的範例是資料庫裡真的那一列、每一列事件的屬性都符合 events.md、
        artifacts/baseline_numbers.json 和 SQL 現算的一致。有任何 FAIL 就 exit 1。

  uv run python scripts/trace.py metrics
  uv run python scripts/trace.py metrics --write-baseline   # 資料或查詢改過之後，重算 baseline_numbers.json

  chain  PRD 與驗收情境的編號鏈（Ch 16–17）：
        (a) PRD 需求表的每一列 REQ 都定義在 prioritization.csv，並且各至少對到一個 PRB、INS、OPT，
            這些編號都「定義」在上游檔案裡（標題開頭或表格第一欄，不是只被提到）
        (b) prioritization.csv 裡 MoSCoW = Must 的 REQ 都出現在 PRD 需求表裡
        (c) 驗收情境表的每一列 AC 至少對到一個 REQ，而且那個 REQ 在 PRD 需求表裡；AC 編號不重複；
            PRD 需求表的每一條 REQ 至少有一條 AC
        (d) PRD 與驗收情境引用的 MET、EVT 都定義在 metrics.md、events.md
        (e) PRD 裡表頭含「逐字引用」的表格，每個 `…` 片段都逐字出現在 prompt 檔裡（PRD 與 prompt v1 的對應表）
        需求表＝第一欄是 REQ-nn 的表格列；驗收情境表＝第一欄是 AC-nn 的表格列。
        一列都沒有（需求、AC、對應表引用）也算 FAIL，避免空檔案「全綠」。有任何 FAIL 就 exit 1。

  uv run python scripts/trace.py chain
  uv run python scripts/trace.py chain --artifacts /tmp/某個副本/artifacts   # 對副本跑（例如故意改錯的對照組）

  evidence  一頁案例與證據索引（Ch 34；實作在 scripts/trace_evidence.py，格式與檢查項目見那裡的說明）：
        每條宣稱〔Cn〕至少被一條 EV 引用、EV 支持的宣稱都在案例裡、每條 EV 的產物路徑存在、
        引用的段落標題（《標題》）與逐字片段（`…`）真的在那個檔、那一節裡。有任何 FAIL 就 exit 1。

  uv run python scripts/trace.py evidence
  uv run python scripts/trace.py evidence --case /tmp/某個副本/case-study.md --index /tmp/某個副本/evidence-index.md
"""
import argparse
import csv
import json
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
FB_RE = re.compile(r"FB-\d{2,3}")
ANCHOR = re.compile(r"」\s*[（(]\s*(FB-\d{2,3})\s*[）)]")
ELLIPSIS = re.compile(r"…+|\.{3,}")


def norm(s: str) -> str:
    return re.sub(r"\s+", "", s.replace("<br>", " "))


def load_feedback(path: pathlib.Path) -> dict:
    with path.open(encoding="utf-8", newline="") as f:
        return {r["id"]: r["text"] for r in csv.DictReader(f)}


def split_row(line: str) -> list:
    cells = line.strip().strip("|").split("|")
    return [c.strip() for c in cells]


def tables(md: str):
    """產生 (表頭, [(行號, 儲存格...)])；只認「表頭列＋分隔列」開頭的 markdown 表格。"""
    lines = md.splitlines()
    i = 0
    while i < len(lines) - 1:
        head, sep = lines[i], lines[i + 1]
        if head.lstrip().startswith("|") and re.fullmatch(r"\s*\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)*\|?\s*", sep):
            header = split_row(head)
            rows, j = [], i + 2
            while j < len(lines) and lines[j].lstrip().startswith("|"):
                rows.append((j + 1, split_row(lines[j])))
                j += 1
            yield header, rows
            i = j
        else:
            i += 1


def quotes(cell: str):
    """把原句欄切成 [(引文, FB, 問題)]。以「」（FB-nn）」為句尾，往前找這一段的第一個「當句首。"""
    out, pos = [], 0
    for m in ANCHOR.finditer(cell):
        seg = cell[pos:m.start()]
        k = seg.find("「")
        if k < 0:
            out.append((seg.strip(), m.group(1), "括號不成對：找不到這句的「"))
        else:
            out.append((seg[k + 1:], m.group(1), None))
        pos = m.end()
    rest = cell[pos:]
    if "「" in rest:
        out.append((rest[rest.find("「") + 1:].split("」")[0], None, "引文沒有標（FB-nn）出處"))
    return out


def verbatim(q: str, text: str) -> str:
    """回傳 exact / elided / missing。"""
    nq, nt = norm(q), norm(text)
    if nq and nq in nt:
        return "exact"
    parts = [norm(p) for p in ELLIPSIS.split(q) if norm(p)]
    if len(parts) > 1:
        at = 0
        for p in parts:
            k = nt.find(p, at)
            if k < 0:
                return "missing"
            at = k + len(p)
        return "elided"
    return "missing"


def first_mismatch(q: str, text: str) -> str:
    """引文從哪裡開始對不上：找出原文裡有的最長開頭，列出兩邊接下來的幾個字。"""
    nq, nt = norm(q), norm(text)
    k = 0
    while k < len(nq) and nq[:k + 1] in nt:
        k += 1
    if k == 0:
        return "開頭第一個字就對不上"
    j = nt.find(nq[:k])
    return f"「{nq[max(0, k - 8):k]}」之後，引文是「{nq[k:k + 8]}」，原文是「{nt[j + k:j + k + 8]}」"


def cite(md_path: pathlib.Path, csv_path: pathlib.Path, as_json: bool) -> int:
    fb = load_feedback(csv_path)
    md = md_path.read_text(encoding="utf-8")
    results, n_tables = [], 0
    for header, rows in tables(md):
        cols = {name: i for i, name in enumerate(header)}
        sup_i = next((i for n, i in cols.items() if "支持" in n), None)
        quo_i = next((i for n, i in cols.items() if "原句" in n), None)
        cnt_i = next((i for n, i in cols.items() if "則數" in n), None)
        if sup_i is None or quo_i is None:
            continue
        n_tables += 1
        for lineno, cells in rows:
            cells += [""] * (len(header) - len(cells))
            label = re.sub(r"\*\*|__", "", cells[0]).strip()
            fails, warns = [], []
            listed = FB_RE.findall(cells[sup_i])
            support = list(dict.fromkeys(listed))
            if len(listed) != len(support):
                warns.append("支持欄重複列了同一則")
            for x in support:
                if x not in fb:
                    fails.append(f"(a) {x} 不存在")
            qs = quotes(cells[quo_i])
            n_ok = 0
            for q, src, prob in qs:
                short = (q[:18] + "…") if len(q) > 18 else q
                if prob:
                    fails.append(f"(b) {prob}：「{short}」")
                    continue
                if src not in fb:
                    fails.append(f"(a) 引文標的 {src} 不存在")
                    continue
                v = verbatim(q, fb[src])
                if v == "exact":
                    n_ok += 1
                elif v == "elided":
                    warns.append(f"(b) 刪節引文，不算逐字：「{short}」（{src}）")
                else:
                    elsewhere = [k for k, t in fb.items() if k != src and verbatim(q, t) == "exact"]
                    hint = f"；這句在 {'、'.join(elsewhere)}" if elsewhere else ""
                    where = "" if elsewhere else f"；{first_mismatch(q, fb[src])}"
                    fails.append(f"(b) 不在 {src} 原文裡：「{short}」{hint}{where}")
                if src in fb and src not in support:
                    fails.append(f"(b) 引文出自 {src}，但 {src} 不在支持欄")
            if not qs:
                fails.append("(b) 沒有任何引文")
            count = None
            if cnt_i is not None:
                m = re.search(r"\d+", cells[cnt_i])
                count = int(m.group(0)) if m else None
                if count is None:
                    fails.append("(c) 則數欄沒有數字")
                elif count != len(support):
                    fails.append(f"(c) 則數寫 {count}，支持欄列了 {len(support)} 則")
            # 「單則」要寫在則數欄（例如 1（單則））；沒有則數欄的表寫在「狀態」欄。列名、引文裡出現的不算。
            mark_cols = [cnt_i] if cnt_i is not None else [i for n, i in cols.items() if "狀態" in n]
            single = any("單則" in cells[i] for i in mark_cols)
            if len(support) == 1 and not single:
                fails.append("(d) 只有一則支持，沒有標「單則」")
            if single and len(support) > 1:
                warns.append(f"(d) 標了單則，支持欄卻有 {len(support)} 則")
            status = "FAIL" if fails else ("WARN" if warns else "OK")
            results.append({"line": lineno, "row": label, "support": support, "count": count,
                            "quotes": len(qs), "quotes_exact": n_ok, "status": status, "problems": fails + warns})
    summary = {"file": str(md_path), "csv": str(csv_path), "n_feedback": len(fb), "tables": n_tables,
               "rows": len(results), **{k: sum(r["status"] == k for r in results) for k in ("OK", "WARN", "FAIL")}}
    if as_json:
        print(json.dumps({"summary": summary, "rows": results}, ensure_ascii=False, indent=1))
    else:
        print(f"cite {md_path} ← {csv_path}（{len(fb)} 則回饋；檢查 {n_tables} 張表、{len(results)} 列）")
        for r in results:
            cnt = "-" if r["count"] is None else r["count"]
            print(f"  [{r['status']:4}] 第 {r['line']} 行 {r['row'][:28]}：支持 {len(r['support'])} 則、則數 {cnt}、"
                  f"引文逐字 {r['quotes_exact']}/{r['quotes']}")
            for p in r["problems"]:
                print(f"         - {p}")
        print(f"總計：OK {summary['OK']}、WARN {summary['WARN']}、FAIL {summary['FAIL']}")
    if n_tables == 0:
        print("找不到同時有「支持」與「原句」欄的表格", file=sys.stderr)
        return 2
    return 1 if summary["FAIL"] else 0


ID_RE = {k: re.compile(rf"(?<![A-Za-z0-9-]){k}-(?:\d{{2,3}}|[A-Z])(?![A-Za-z0-9])") for k in ("PRB", "INS", "OPT", "REQ", "AC", "MET", "EVT")}
DEF_HEAD = re.compile(r"^#{1,6}\s+\**\s*([A-Z]{2,3}-(?:\d{2,3}|[A-Z]))(?![A-Za-z0-9])")
DEF_CELL = re.compile(r"^\|\s*\**\s*([A-Z]{2,3}-(?:\d{2,3}|[A-Z]))(?![A-Za-z0-9])")
CODE_SPAN = re.compile(r"`([^`\n]+)`")


def defined_ids(path: pathlib.Path) -> set:
    """一個編號「定義」在檔案裡＝出現在標題開頭（## PRB-01 …）或表格列的第一欄（| INS-01 | …）。"""
    out = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        m = DEF_HEAD.match(line) or DEF_CELL.match(line)
        if m:
            out.add(m.group(1))
    return out


def id_rows(md: str, prefix: str):
    """第一欄是 prefix-nn 的表格列：產生 (行號, 編號, 整列文字)。"""
    pat = re.compile(rf"^\|\s*\**\s*({prefix}-\d{{2,3}})(?![A-Za-z0-9])")
    for i, line in enumerate(md.splitlines(), 1):
        m = pat.match(line)
        if m:
            yield i, m.group(1), line


def chain(art: pathlib.Path, prompt_path: pathlib.Path, as_json: bool) -> int:
    paths = {"prd": art / "prd.md", "acceptance": art / "acceptance.md", "problem": art / "problem-statement.md",
             "insights": art / "insights.md", "options": art / "options.md", "csv": art / "prioritization.csv",
             "metrics": art / "metrics.md", "events": art / "events.md", "prompt": prompt_path}
    missing = [f"{k}: {p}" for k, p in paths.items() if not p.exists()]
    if missing:
        print("找不到檔案：" + "；".join(missing), file=sys.stderr)
        return 2
    with paths["csv"].open(encoding="utf-8", newline="") as f:
        csv_rows = list(csv.DictReader(f))
    req_def = {r["id"] for r in csv_rows}
    must = [r["id"] for r in csv_rows if r.get("moscow", "").strip().lower() == "must"]
    defs = {"PRB": defined_ids(paths["problem"]), "INS": defined_ids(paths["insights"]),
            "OPT": defined_ids(paths["options"]), "MET": defined_ids(paths["metrics"]),
            "EVT": defined_ids(paths["events"])}
    defs = {k: {x for x in v if x.startswith(k + "-")} for k, v in defs.items()}
    prd = paths["prd"].read_text(encoding="utf-8")
    acc = paths["acceptance"].read_text(encoding="utf-8")
    prompt = paths["prompt"].read_text(encoding="utf-8")
    checks = []  # (類別, 位置, 狀態, 說明)

    def add(kind, where, ok, msg):
        checks.append({"check": kind, "where": where, "status": "OK" if ok else "FAIL", "detail": msg})

    # (a) 需求表
    prd_reqs = []
    for ln, rid, line in id_rows(prd, "REQ"):
        cells = split_row(line)[1:]
        rest = " ".join(cells)
        prd_reqs.append(rid)
        probs = []
        if rid not in req_def:
            probs.append(f"{rid} 不在 prioritization.csv")
        cited = {}
        for k in ("PRB", "INS", "OPT"):
            ids = list(dict.fromkeys(ID_RE[k].findall(rest)))
            cited[k] = ids
            if not ids:
                probs.append(f"沒有對到任何 {k}")
            probs += [f"{x} 沒有定義在上游檔案" for x in ids if x not in defs[k]]
        add("a", f"prd.md 第 {ln} 行 {rid}", not probs,
            "；".join(probs) if probs else "、".join(x for k in cited for x in cited[k]))
    if not prd_reqs:
        add("a", "prd.md", False, "找不到需求表（第一欄是 REQ-nn 的表格列）")
    dup = sorted({x for x in prd_reqs if prd_reqs.count(x) > 1})
    if dup:
        add("a", "prd.md", False, f"需求表重複列：{'、'.join(dup)}")
    # (b) Must 都在 PRD
    miss = [x for x in must if x not in prd_reqs]
    add("b", "prioritization.csv → prd.md", not miss,
        f"Must 缺：{'、'.join(miss)}" if miss else f"Must {len(must)} 條都在 PRD 需求表")
    # (c) 驗收情境
    acs, covered = [], set()
    for ln, aid, line in id_rows(acc, "AC"):
        acs.append(aid)
        reqs = list(dict.fromkeys(ID_RE["REQ"].findall(" ".join(split_row(line)[1:]))))
        probs = []
        if not reqs:
            probs.append("沒有對到任何 REQ")
        for r in reqs:
            if r not in req_def:
                probs.append(f"{r} 不在 prioritization.csv")
            elif r not in prd_reqs:
                probs.append(f"{r} 不在 PRD 需求表")
        covered.update(reqs)
        add("c", f"acceptance.md 第 {ln} 行 {aid}", not probs, "；".join(probs) if probs else "、".join(reqs))
    if not acs:
        add("c", "acceptance.md", False, "找不到驗收情境表（第一欄是 AC-nn 的表格列）")
    dup = sorted({x for x in acs if acs.count(x) > 1})
    if dup:
        add("c", "acceptance.md", False, f"AC 編號重複：{'、'.join(dup)}")
    uncovered = [x for x in prd_reqs if x not in covered]
    add("c", "prd.md → acceptance.md", not uncovered,
        f"沒有 AC 的 REQ：{'、'.join(uncovered)}" if uncovered else f"PRD 的 {len(prd_reqs)} 條 REQ 都有 AC")
    # (d) MET、EVT
    for name, text in (("prd.md", prd), ("acceptance.md", acc)):
        for k in ("MET", "EVT"):
            ids = sorted(set(ID_RE[k].findall(text)))
            bad = [x for x in ids if x not in defs[k]]
            add("d", f"{name} 的 {k}", not bad,
                f"沒有定義：{'、'.join(bad)}" if bad else f"引用 {len(ids)} 個，都有定義")
    # (e) 對應表逐字引用
    n_quotes = 0
    for header, rows in tables(prd):
        qi = next((i for i, h in enumerate(header) if "逐字引用" in h), None)
        if qi is None:
            continue
        for ln, cells in rows:
            cells += [""] * (len(header) - len(cells))
            for q in CODE_SPAN.findall(cells[qi]):
                n_quotes += 1
                ok = q in prompt
                add("e", f"prd.md 第 {ln} 行", ok,
                    ("逐字：" if ok else f"不在 {paths['prompt'].name} 裡：") + (q[:24] + "…" if len(q) > 24 else q))
    if n_quotes == 0:
        add("e", "prd.md", False, "找不到表頭含「逐字引用」的對應表，或表裡沒有 `…` 引用")
    n_fail = sum(c["status"] == "FAIL" for c in checks)

    def show(p: pathlib.Path) -> str:  # lab 底下的路徑印相對路徑，輸出才能凍結進 repo
        p = p.resolve()
        return str(p.relative_to(LAB)) if p.is_relative_to(LAB) else str(p)

    summary = {"artifacts": show(art), "prompt": show(paths["prompt"]), "req_rows": len(prd_reqs), "ac_rows": len(acs),
               "must_in_csv": len(must), "prompt_quotes": n_quotes, "checks": len(checks),
               "OK": len(checks) - n_fail, "FAIL": n_fail}
    if as_json:
        print(json.dumps({"summary": summary, "checks": checks}, ensure_ascii=False, indent=1))
    else:
        print(f"chain {show(art)}（prompt：{show(paths['prompt'])}）")
        print(f"  需求表 {len(prd_reqs)} 列；Must（csv）{len(must)} 條；驗收情境 {len(acs)} 列；對應表引用 {n_quotes} 段")
        for c in checks:
            print(f"  [{c['status']:4}] ({c['check']}) {c['where']}：{c['detail']}")
        print(f"總計：OK {summary['OK']}、FAIL {summary['FAIL']}")
    return 1 if n_fail else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cite", help="主題表／洞察卡的引用核對（FB 存在、逐字、則數、單則）")
    c.add_argument("md", type=pathlib.Path)
    c.add_argument("--csv", type=pathlib.Path, required=True, help="去識別後的回饋 CSV（欄位要有 id、text）")
    c.add_argument("--json", action="store_true")
    try:  # metrics 的實作在同目錄的 trace_metrics.py；單獨複製 trace.py 出去時，cite 照樣能用
        import trace_metrics
    except ImportError:
        trace_metrics = None
    if trace_metrics is not None:
        m = sub.add_parser("metrics", help="指標字典 ↔ 事件規格 ↔ events.db（EVT 存在、SQL 跑得出數字、基準值一致、事件屬性合規格）")
        trace_metrics.add_arguments(m)
    ch = sub.add_parser("chain", help="PRD 與驗收情境的編號鏈（REQ→PRB／INS／OPT、AC→REQ、MET／EVT 存在、對應表逐字）")
    ch.add_argument("--artifacts", type=pathlib.Path, default=LAB / "artifacts",
                    help="產物資料夾（預設 artifacts/；裡面要有 prd.md、acceptance.md 與上游檔案）")
    ch.add_argument("--prompt", type=pathlib.Path, default=LAB / "prompts" / "booking_v1.md",
                    help="對應表引用的 prompt 檔（預設 prompts/booking_v1.md）")
    ch.add_argument("--json", action="store_true")
    try:  # evidence 的實作在同目錄的 trace_evidence.py
        import trace_evidence
    except ImportError:
        trace_evidence = None
    if trace_evidence is not None:
        ev = sub.add_parser("evidence", help="一頁案例的宣稱 C ↔ 證據索引 EV ↔ 產物（EV 存在、路徑存在、標題與逐字片段找得到）")
        trace_evidence.add_arguments(ev)
    a = ap.parse_args()
    if a.cmd == "cite":
        return cite(a.md, a.csv, a.json)
    if a.cmd == "chain":
        return chain(a.artifacts, a.prompt, a.json)
    if a.cmd == "metrics":
        return trace_metrics.run(a)
    if a.cmd == "evidence":
        return trace_evidence.run(a)
    return 2


if __name__ == "__main__":
    sys.exit(main())
