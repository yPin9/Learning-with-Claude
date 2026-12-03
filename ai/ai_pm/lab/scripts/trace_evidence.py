#!/usr/bin/env python3
"""trace.py evidence 的實作：一頁案例的宣稱（C）↔ 證據索引（EV）↔ 產物（Ch 34）。

  uv run python scripts/trace.py evidence
  uv run python scripts/trace.py evidence --case artifacts/case-study.md --index artifacts/evidence-index.md --json

約定格式

- 案例（case-study.md）：每一句宣稱的句尾標〔C1〕〔C2〕…（全形六角括號）。一個編號只能出現一次；
  編號可以有缺號（撤回的宣稱保留原編號、不重排，撤回寫在檔尾的修訂紀錄，用不帶括號的 C12 寫）。
- 證據索引（evidence-index.md）：第一欄是 EV-nn 的表格列，表頭要有「支持」「產物」「位置」「種類」四欄：

  | 證據 | 支持的宣稱 | 產物 | 位置 | 種類 |
  |---|---|---|---|---|
  | EV-01 | C1、C3 | `artifacts/launch-decision.md` | 《結論：只開試點》 `**有一條：GATE-03**` | 定案文件 |

  - 產物：一個路徑，放在反引號裡，相對於 lab/（例如 `runs/ch32_compare/x_breakdown.txt`、`KEY_NUMBERS.md`）。
  - 位置：兩種錨點，至少一個。
      《標題》：markdown 檔裡的段落標題（任何層級）。比對時去掉 #、*、反引號與空白；標題「等於」或「以它開頭、
               下一個字不是英數字」都算（所以《V6》對得到 KEY_NUMBERS 的「## V6. 改善來源拆解（Ch 32）」，
               對不到「## V. …」）。非 markdown 檔沒有標題，不能用。
      `逐字`：這段文字要逐字出現在產物裡（忽略空白）。同一列有《標題》時，逐字錨點必須落在其中一個標題的
               那一節裡（到下一個同級或更高級的標題為止），只出現在別節算錯。非 markdown 檔一定要有逐字錨點。
               逐字錨點要引用表格列時，裡面的直線寫成 \\|（例如 `12 個月 ROI \\| -0.998 \\| -0.91`），
               比對時還原成 |。
  - 種類：凍結 run、腳本輸出、作者標註、定案文件 四選一。

檢查（任何一項 FAIL 就 exit 1；找不到案例或索引檔 exit 2）

  (a) 案例至少有一條宣稱；宣稱編號不重複
  (b) 每條宣稱至少被一條 EV 引用
  (c) EV 編號不重複；每條 EV 至少支持一條宣稱，而且支持的宣稱都在案例裡
  (d) 產物路徑存在、是檔案、在 lab/ 底下
  (e) 位置至少一個錨點；《標題》存在；`逐字` 存在（有標題時要在那一節）
  (f) 種類是四種之一
  WARN（不擋）：一條宣稱裡有數字（去掉 FB-01、C1、v2 這類編號與日期後還有數字），但支持它的 EV 全是「定案文件」——
        數字類宣稱應該指到腳本輸出或凍結 run，不是別的敘述文件。

這支檢查只回答「證據在不在、指得到」，不回答「證據支不支持這句話」；後者要人讀，或請全新 context 的
Claude 逐條讀（runs/ch34_claim_check）。
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
KINDS = ("凍結 run", "腳本輸出", "作者標註", "定案文件")
CLAIM_TOKEN = re.compile(r"〔(C\d+)〕")
CLAIM_ID = re.compile(r"(?<![A-Za-z0-9-])C\d+(?![A-Za-z0-9])")
EV_ROW = re.compile(r"^\|\s*\**\s*(EV-\d{2,3})(?![A-Za-z0-9])")
HEAD_ANCHOR = re.compile(r"《([^》]+)》")
CODE_ANCHOR = re.compile(r"`([^`\n]+)`")
HEADING = re.compile(r"^(#{1,6})\s+(.*\S)\s*$")
# 去掉編號、日期、版本號之後還有數字，才算「數字類宣稱」
ID_LIKE = re.compile(r"[A-Z]{1,4}-\d+[A-Za-z]?|〔C\d+〕|(?<![A-Za-z])[vV]\d+(?:\.\d+)*|\d{4}-\d{2}(?:-\d{2})?|Ch\s*\d+|Part\s*\d+|S\d|R\d|B\d+|P\d+")


def norm(s: str) -> str:
    return re.sub(r"[\s`*]", "", s.replace("\\|", "|"))


def split_row(line: str) -> list:
    """切表格列；儲存格裡寫成 \\| 的直線不切（逐字錨點要引用表格列時用）。"""
    return [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]


def show(p: pathlib.Path) -> str:
    p = p.resolve()
    return str(p.relative_to(LAB)) if p.is_relative_to(LAB) else str(p)


def strip_code(md: str) -> str:
    """去掉 ``` 區塊，避免程式碼裡的 # 被當成標題。行數保留（換成空行）。"""
    out, fence = [], False
    for line in md.splitlines():
        if line.lstrip().startswith("```"):
            fence = not fence
            out.append("")
            continue
        out.append("" if fence else line)
    return "\n".join(out)


def headings(md: str):
    """[(行索引, 層級, 正規化標題)]"""
    res = []
    for i, line in enumerate(strip_code(md).splitlines()):
        m = HEADING.match(line)
        if m:
            res.append((i, len(m.group(1)), norm(m.group(2))))
    return res


def heading_match(want: str, have: str) -> bool:
    w = norm(want)
    if not w:
        return False
    if have == w:
        return True
    return have.startswith(w) and not re.match(r"[A-Za-z0-9]", have[len(w)])


def section_text(md: str, heads, idx: int) -> str:
    lines = md.splitlines()
    start, level = heads[idx][0], heads[idx][1]
    end = len(lines)
    for i, lv, _ in heads[idx + 1:]:
        if lv <= level:
            end = i
            break
    return "\n".join(lines[start:end])


def claims(md: str):
    """案例裡的宣稱：{編號: (行號, 句子)}；句子＝從上一個句號、換行或上一個宣稱標記到這個標記之間的文字。"""
    found, dups = {}, []
    for ln, line in enumerate(md.splitlines(), 1):
        pos = 0
        for m in CLAIM_TOKEN.finditer(line):
            seg = line[pos:m.start()]
            k = max(seg.rfind(x) for x in "。！？；")
            sent = seg[k + 1:] if k >= 0 else seg
            pos = m.end()
            cid = m.group(1)
            if cid in found:
                dups.append((cid, ln))
            else:
                found[cid] = (ln, sent.strip(" |-"))
    return found, dups


def is_numeric(sentence: str) -> bool:
    s = re.sub(r"^\s*\d+[.、]\s*", "", sentence)  # 編號清單的序號不算
    s = CLAIM_ID.sub("", ID_LIKE.sub("", s))
    return bool(re.search(r"\d", s))


def ev_rows(md: str):
    """產生 (行號, 表頭, 儲存格)；只認第一欄是 EV-nn 的列，表頭取這張表的表頭。"""
    lines = md.splitlines()
    header = None
    for i, line in enumerate(lines):
        s = line.strip()
        if s.startswith("|") and i + 1 < len(lines) and re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", lines[i + 1]) and "-" in lines[i + 1]:
            header = split_row(line)
            continue
        if EV_ROW.match(line):
            yield i + 1, header, split_row(line)


def check_anchor_file(path: pathlib.Path, loc: str):
    """回傳 (錨點數, 問題清單)。"""
    probs = []
    text = path.read_text(encoding="utf-8", errors="replace")
    heads_want = HEAD_ANCHOR.findall(loc)
    codes = CODE_ANCHOR.findall(HEAD_ANCHOR.sub("", loc))
    n = len(heads_want) + len(codes)
    if n == 0:
        return 0, ["(e) 位置沒有任何錨點（《標題》或 `逐字`）"]
    is_md = path.suffix.lower() == ".md"
    sections = []
    if heads_want:
        if not is_md:
            probs.append(f"(e) {path.suffix or '這個檔'} 不是 markdown，沒有標題可以對：《{heads_want[0]}》")
        else:
            hs = headings(text)
            for w in heads_want:
                idx = [k for k, h in enumerate(hs) if heading_match(w, h[2])]
                if not idx:
                    probs.append(f"(e) 找不到標題《{w}》")
                else:
                    sections += [section_text(text, hs, k) for k in idx]
    if not is_md and not codes:
        probs.append("(e) 非 markdown 檔要有 `逐字` 錨點")
    whole = norm(text)
    for c in codes:
        nc = norm(c)
        if not nc:
            probs.append("(e) 空的逐字錨點")
            continue
        if sections:
            if not any(nc in norm(s) for s in sections):
                where = "，但在檔案的別節" if nc in whole else ""
                short = c if len(c) <= 30 else c[:30] + "…"
                probs.append(f"(e) 《{'》《'.join(heads_want)}》這一節裡沒有 `{short}`{where}")
        elif nc not in whole:
            short = c if len(c) <= 30 else c[:30] + "…"
            probs.append(f"(e) 產物裡沒有 `{short}`")
    return n, probs


def run(a) -> int:
    case_p, index_p, root = a.case.resolve(), a.index.resolve(), a.root.resolve()
    missing = [show(p) for p in (case_p, index_p) if not p.exists()]
    if missing:
        print("找不到檔案：" + "、".join(missing), file=sys.stderr)
        return 2
    case_md = case_p.read_text(encoding="utf-8")
    idx_md = index_p.read_text(encoding="utf-8")
    cl, dups = claims(case_md)
    checks = []

    def add(kind, where, status, msg):
        checks.append({"check": kind, "where": where, "status": status, "detail": msg})

    # (a)
    if not cl:
        add("a", show(case_p), "FAIL", "案例裡找不到任何〔Cn〕宣稱")
    for cid, ln in dups:
        add("a", f"{show(case_p)} 第 {ln} 行", "FAIL", f"{cid} 重複標記（第一次在第 {cl[cid][0]} 行）")
    # EV 列
    evs, seen = [], {}
    support = {c: [] for c in cl}
    ev_kind = {}
    for ln, header, cells in ev_rows(idx_md):
        eid = re.sub(r"\*", "", cells[0]).strip()
        where = f"{show(index_p)} 第 {ln} 行 {eid}"
        probs, warns = [], []
        cols = {name: i for i, name in enumerate(header or [])}
        gi = lambda key: next((i for n, i in cols.items() if key in n), None)  # noqa: E731
        si, pi, li, ki = gi("支持"), gi("產物"), gi("位置"), gi("種類")
        if None in (si, pi, li, ki):
            add("c", where, "FAIL", "這張表的表頭缺「支持」「產物」「位置」「種類」其中一欄")
            continue
        cells += [""] * (len(header) - len(cells))
        if eid in seen:
            probs.append(f"(c) {eid} 重複（第一次在第 {seen[eid]} 行）")
        seen.setdefault(eid, ln)
        sup = list(dict.fromkeys(CLAIM_ID.findall(cells[si])))
        if not sup:
            probs.append("(c) 沒有支持任何宣稱")
        for c in sup:
            if c not in cl:
                probs.append(f"(c) {c} 不在案例裡")
            else:
                support[c].append(eid)
        paths = CODE_ANCHOR.findall(cells[pi])
        n_anchor = 0
        if len(paths) != 1:
            probs.append(f"(d) 產物欄要剛好一個反引號路徑，現在 {len(paths)} 個")
        else:
            p = (root / paths[0]).resolve()
            if not p.is_relative_to(root):
                probs.append(f"(d) {paths[0]} 不在 lab/ 底下")
            elif not p.exists():
                probs.append(f"(d) {paths[0]} 不存在")
            elif not p.is_file():
                probs.append(f"(d) {paths[0]} 不是檔案")
            else:
                n_anchor, ps = check_anchor_file(p, cells[li])
                probs += ps
        kind = cells[ki].strip()
        ev_kind[eid] = kind
        if kind not in KINDS:
            probs.append(f"(f) 種類「{kind}」不是 {'／'.join(KINDS)} 之一")
        status = "FAIL" if probs else "OK"
        evs.append({"line": ln, "ev": eid, "supports": sup, "path": paths[0] if len(paths) == 1 else None,
                    "anchors": n_anchor, "kind": kind, "status": status, "problems": probs + warns})
    if not evs:
        add("c", show(index_p), "FAIL", "證據索引裡找不到任何 EV-nn 列")
    # (b) 與 WARN
    claim_rows = []
    for c, (ln, sent) in sorted(cl.items(), key=lambda kv: int(kv[0][1:])):
        e = support[c]
        probs = [] if e else ["(b) 沒有任何 EV 支持"]
        warns = []
        if e and is_numeric(sent) and all(ev_kind.get(x) == "定案文件" for x in e):
            warns.append("數字類宣稱只有「定案文件」支持，沒有腳本輸出或凍結 run")
        claim_rows.append({"claim": c, "line": ln, "evidence": e, "numeric": is_numeric(sent),
                           "status": "FAIL" if probs else ("WARN" if warns else "OK"), "problems": probs + warns,
                           "text": sent[:60]})
    n_fail = sum(r["status"] == "FAIL" for r in claim_rows) + sum(r["status"] == "FAIL" for r in evs) + \
        sum(c["status"] == "FAIL" for c in checks)
    n_warn = sum(r["status"] == "WARN" for r in claim_rows)
    summary = {"case": show(case_p), "index": show(index_p), "claims": len(cl), "evidence": len(evs),
               "claims_numeric": sum(r["numeric"] for r in claim_rows),
               "OK": sum(r["status"] == "OK" for r in claim_rows) + sum(r["status"] == "OK" for r in evs),
               "WARN": n_warn, "FAIL": n_fail}
    if a.json:
        print(json.dumps({"summary": summary, "claims": claim_rows, "evidence": evs, "checks": checks},
                         ensure_ascii=False, indent=1))
    else:
        print(f"evidence {show(case_p)} ↔ {show(index_p)}（宣稱 {len(cl)} 條、證據 {len(evs)} 條）")
        for c in checks:
            print(f"  [{c['status']:4}] ({c['check']}) {c['where']}：{c['detail']}")
        print("宣稱 → 證據")
        for r in claim_rows:
            print(f"  [{r['status']:4}] {r['claim']}（第 {r['line']} 行）← {'、'.join(r['evidence']) or '—'}")
            for p in r["problems"]:
                print(f"         - {p}")
        print("證據 → 產物")
        for r in evs:
            print(f"  [{r['status']:4}] {r['ev']}（第 {r['line']} 行）{r['path'] or '—'}：錨點 {r['anchors']}、"
                  f"支持 {'、'.join(r['supports']) or '—'}、{r['kind'] or '—'}")
            for p in r["problems"]:
                print(f"         - {p}")
        print(f"總計：宣稱 {len(cl)}（數字類 {summary['claims_numeric']}）、證據 {len(evs)}；"
              f"OK {summary['OK']}、WARN {n_warn}、FAIL {n_fail}")
    return 1 if n_fail else 0


def add_arguments(p: argparse.ArgumentParser) -> None:
    p.add_argument("--case", type=pathlib.Path, default=LAB / "artifacts" / "case-study.md")
    p.add_argument("--index", type=pathlib.Path, default=LAB / "artifacts" / "evidence-index.md")
    p.add_argument("--root", type=pathlib.Path, default=LAB,
                   help="證據索引裡的路徑相對於哪個資料夾（預設 lab/）")
    p.add_argument("--json", action="store_true")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    add_arguments(ap)
    sys.exit(run(ap.parse_args()))
