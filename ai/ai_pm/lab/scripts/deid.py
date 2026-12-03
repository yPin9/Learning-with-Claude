#!/usr/bin/env python3
"""回饋去識別：規則式遮罩 ＋ 名冊比對 ＋ 人工複核清單；同一批裡同一個名字對到同一個代號。

用法（在 lab/ 底下）：
  uv run python scripts/deid.py data/feedback/raw/batch1.csv
      → data/feedback/deid/batch1.csv
        data/feedback/private/mapping.csv（代號對照表，只更新這一批的列）
        data/feedback/private/deid_log_batch1.csv（逐筆替換紀錄：原文 → 替換）
  uv run python scripts/deid.py data/feedback/raw/batch1.csv --no-review --out-dir /tmp/aipm/ch03/pass1
      → 第一輪：只用規則與名冊、不套人工複核清單；輸出寫到別的目錄，不動 private/
  uv run python scripts/deid.py --check --no-review /tmp/aipm/ch03/pass1/deid/batch1.csv
      → 對第一輪的輸出掃殘留（不套人工複核清單與允許清單）
  uv run python scripts/deid.py --check data/feedback/deid/batch1.csv
      → 掃殘留。「確定殘留」＝規則或名冊抓得到卻還在；「疑似」＝暱稱、稱謂、公司、地址、
        長數字、英文名等線索，要人判斷。有任何一項（不在允許清單裡）就 exit 1。

處理順序：
  1. 規則（格式固定的）：email、身分證／居留證、員工編號、手機、市話 → 換成〔email〕這類類型標記，不可回推。
  2. 名冊（private/roster.csv）與人工複核清單（private/review_terms.csv）裡的名字 →
     人名換成「人員A、人員B…」，公司換成「客戶甲、客戶乙…」，地址換成〔地址〕。
     代號依「第一次出現」的順序給，名冊的先給、人工複核補的排在後面，所以補遮不會讓舊代號位移。
     tenant 欄也換成公司代號：保留「幾家租戶」這個分析需要的資訊，不保留是哪一家。
  3. date、channel、role 原樣保留（分析要用）；id 原樣保留（回溯要用）。

代號只在同一批之內一致：batch1 的「人員A」和 batch2 的「人員A」不是同一個人。
只用標準函式庫。private/ 底下的東西真實情境下不上傳、不進版控（見 private/README.md）。
"""
import argparse
import csv
import pathlib
import re
import sys

LAB = pathlib.Path(__file__).resolve().parent.parent
FB_DIR = LAB / "data" / "feedback"
FIELDS = ["id", "date", "channel", "tenant", "role", "text"]

# 1. 規則。順序有關：email 先處理，免得 email 裡的數字被當成電話。
RULES = [
    ("email", "〔email〕", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")),
    # 身分證 [A-Z][12]＋8 碼；居留證舊式第二碼 A–D、新式第二碼 8/9
    ("證號", "〔證號〕", re.compile(r"(?<![A-Za-z0-9])[A-Z][12A-D89]\d{8}(?!\d)")),
    ("員編", "〔員編〕", re.compile(r"(?<![A-Za-z0-9])E\d{5}(?!\d)")),
    # 09 開頭 10 碼，分隔可以是空白、連字號、點或沒有；也接受 +886 9xx 的國際格式
    ("手機", "〔手機〕", re.compile(r"(?<![\d+])(?:\+886[-\s]?|0)9\d{2}[-\s.]?\d{3}[-\s.]?\d{3}(?!\d)")),
    # 市話：區碼要有括號或後面接分隔，避免把任意長數字當電話
    ("市話", "〔市話〕", re.compile(r"(?<!\d)(?:\(0\d{1,3}\)\s?|0\d{1,3}[-\s])\d{3,4}[-\s]?\d{4}(?!\d)")),
]

# 3. --check 的「疑似」線索：寧可多報，由人判斷
SURNAMES = ("陳林黃張李王吳劉蔡楊許鄭謝郭洪曾邱廖賴徐周葉蘇莊呂江何蕭羅高潘簡朱鍾彭游詹胡施沈余趙盧梁顏柯孫魏"
            "翁戴范宋方鄧杜傅侯曹薛丁卓馬董唐藍石蔣古紀姚連馮歐程湯田康姜白汪鄒尤巫鐘黎涂龔嚴韓袁金童陸夏柳邵")
KNOWN_WORDS = {"Taipei", "Tokyo", "Seoul", "Teams", "Slack", "Google", "Meet", "Excel", "Outlook", "Chrome", "Edge",
               "Email", "Zoom"}
SOFT = [
    ("暱稱", re.compile(rf"(?:小|老)[{SURNAMES}]|阿[一-鿿]")),
    ("稱謂", re.compile(rf"[{SURNAMES}](?:先生|小姐|太太|經理|協理|副總|總監|主任|課長|組長|處長|董事長|特助|老師)")),
    ("公司", re.compile(r"[一-鿿]{2,4}(?:電子|科技|建設|銀行|集團|生技|電機|醫材|旅行社|事務所|股份有限公司|有限公司)")),
    ("地址", re.compile(r"[一-鿿]{1,4}(?:路|街|大道)[一二三四五六七八九十]+段|\d+\s?(?:巷|弄|號|樓)")),
    ("長數字", re.compile(r"\d[\d\s\-.()]{6,}\d")),
    ("@", re.compile(r"@\S+")),
    ("英數編號", re.compile(r"(?<![A-Za-z0-9])[A-Z]{1,2}\d{4,9}(?!\d)")),
    ("英文名", re.compile(r"(?<![A-Za-z])[A-Z][a-z]{2,}(?![A-Za-z])")),
]

PERSON_LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
COMPANY_STEMS = list("甲乙丙丁戊己庚辛壬癸子丑寅卯辰巳午未申酉戌亥")
PLACEHOLDER = {"address": "〔地址〕", "other": "〔其他〕"}


def read_csv(path: pathlib.Path) -> list:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path: pathlib.Path, rows: list, fields: list) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load_terms(roster: pathlib.Path, review: pathlib.Path, use_review: bool) -> dict:
    """term → {canon, kind, source}。canon 是「同一個實體」的鍵：別名（same_as）指回本名。"""
    terms = {}
    for r in read_csv(roster):
        terms[r["name"]] = {"canon": r["name"], "kind": r["kind"], "source": "名冊"}
    if use_review and review.exists():
        for r in read_csv(review):
            if r["term"] in terms:
                print(f"  注意：{r['term']} 已在名冊裡，人工複核清單這一列略過", file=sys.stderr)
                continue
            canon = (r.get("same_as") or "").strip() or r["term"]
            terms[r["term"]] = {"canon": canon, "kind": r["kind"], "source": "人工複核"}
    return terms


def term_regex(terms) -> re.Pattern:
    parts = []
    for t in sorted(terms, key=len, reverse=True):  # 長的先比，避免「陳建宏」被短名字切開
        e = re.escape(t)
        if re.fullmatch(r"[A-Za-z]+", t):  # 英文名要整個字，Bob 不能吃掉 Bobby
            e = rf"(?<![A-Za-z]){e}(?![A-Za-z])"
        parts.append(e)
    return re.compile("|".join(parts)) if parts else re.compile(r"(?!x)x")


def code_for(kind: str, i: int) -> str:
    if kind == "person":
        return "人員" + (PERSON_LETTERS[i] if i < 26 else PERSON_LETTERS[i // 26 - 1] + PERSON_LETTERS[i % 26])
    if kind == "company":
        if i >= len(COMPANY_STEMS):
            raise SystemExit("公司代號用完了（22 個），請擴充 COMPANY_STEMS")
        return "客戶" + COMPANY_STEMS[i]
    return PLACEHOLDER.get(kind, "〔其他〕")


def apply_rules(text: str, log: list, fb: str) -> str:
    for label, mark, rx in RULES:
        def repl(m, label=label, mark=mark):
            log.append({"id": fb, "field": "text", "rule": label, "original": m.group(0), "replacement": mark})
            return mark
        text = rx.sub(repl, text)
    return text


def deidentify(src: pathlib.Path, out_dir: pathlib.Path, roster: pathlib.Path, review: pathlib.Path,
               use_review: bool) -> int:
    batch = src.stem
    rows = read_csv(src)
    terms = load_terms(roster, review, use_review)
    rx = term_regex(terms)
    log = []

    # 第一步：規則遮罩
    masked = []
    for r in rows:
        masked.append({**r, "text": apply_rules(r["text"], log, r["id"])})

    # 第二步：找出每個實體第一次出現的位置，決定代號順序（名冊在前、人工複核在後）
    first = {}  # canon → (rank, row_idx, field_idx, pos, kind, first_fb)

    def seen(canon, kind, source, ri, fi, pos, fb):
        rank = 0 if source in ("名冊", "租戶欄") or terms.get(canon, {}).get("source") == "名冊" else 1
        key = (rank, ri, fi, pos)
        if canon not in first or key < first[canon][:4]:
            first[canon] = (*key, kind, fb)

    for ri, r in enumerate(masked):
        t = r["tenant"]
        info = terms.get(t, {"canon": t, "kind": "company", "source": "租戶欄"})
        seen(info["canon"], "company", info["source"], ri, 0, 0, r["id"])
        for m in rx.finditer(r["text"]):
            info = terms[m.group(0)]
            seen(info["canon"], info["kind"], info["source"], ri, 1, m.start(), r["id"])

    codes, counters = {}, {}
    for canon, (*_, kind, fb) in sorted(first.items(), key=lambda kv: kv[1][:4]):
        n = counters.get(kind, 0)
        codes[canon] = code_for(kind, n)
        if kind in ("person", "company"):
            counters[kind] = n + 1

    # 第三步：替換
    out_rows, counts = [], {}
    for r in masked:
        t = r["tenant"]
        canon = terms.get(t, {"canon": t})["canon"]
        log.append({"id": r["id"], "field": "tenant", "rule": "租戶欄", "original": t, "replacement": codes[canon]})

        def repl(m, fb=r["id"]):
            info = terms[m.group(0)]
            code = codes[info["canon"]]
            log.append({"id": fb, "field": "text", "rule": info["source"], "original": m.group(0), "replacement": code})
            counts[m.group(0)] = counts.get(m.group(0), 0) + 1
            return code

        out_rows.append({**r, "tenant": codes[canon], "text": rx.sub(repl, r["text"])})

    deid_path = out_dir / "deid" / f"{batch}.csv"
    write_csv(deid_path, out_rows, FIELDS)

    # 對照表：這一批的列全部重寫，其他批的列保留
    map_path = out_dir / "private" / "mapping.csv"
    map_fields = ["batch", "code", "kind", "original", "source", "first_seen", "count"]
    keep = [x for x in read_csv(map_path) if x["batch"] != batch] if map_path.exists() else []
    mine = []
    for term, info in terms.items():
        canon = info["canon"]
        if canon not in codes or (term not in counts and term != canon):
            continue
        n = counts.get(term, 0) + sum(1 for r in rows if r["tenant"] == term)
        if n == 0:
            continue
        mine.append({"batch": batch, "code": codes[canon], "kind": info["kind"], "original": term,
                     "source": info["source"], "first_seen": first[canon][5], "count": n})
    mine.sort(key=lambda x: (x["kind"], first[terms[x["original"]]["canon"]][:4]))
    write_csv(map_path, sorted(keep + mine, key=lambda x: x["batch"]) if keep else mine, map_fields)

    log_path = out_dir / "private" / f"deid_log_{batch}.csv"
    write_csv(log_path, log, ["id", "field", "rule", "original", "replacement"])

    # 摘要
    by_rule = {}
    for x in log:
        if x["field"] == "text":
            by_rule[x["rule"]] = by_rule.get(x["rule"], 0) + 1
    rule_part = "、".join(f"{lab} {by_rule.get(lab, 0)}" for lab, _, _ in RULES)
    print(f"{batch}：{len(rows)} 列（{'含' if use_review else '不含'}人工複核清單）")
    print(f"  規則：{rule_part}（共 {sum(by_rule.get(lab, 0) for lab, _, _ in RULES)} 處）")
    kind_zh = {"person": "人", "company": "家公司", "address": "處地址", "other": "項其他"}
    for src_name in ("名冊", "人工複核"):
        hits = [x for x in log if x["field"] == "text" and x["rule"] == src_name]
        distinct = {}
        for x in hits:
            distinct.setdefault(terms[x["original"]]["kind"], set()).add(terms[x["original"]]["canon"])
        kinds = "、".join(f"{len(v)} {kind_zh.get(k, k)}" for k, v in sorted(distinct.items(), key=lambda kv: kv[0] != "person"))
        print(f"  {src_name}：內文 {len(hits)} 處" + (f" → {kinds}" if kinds else ""))
    print(f"  tenant 欄：{len(rows)} 列換成公司代號（{len({r['tenant'] for r in rows})} 家）")
    print(f"  → {deid_path.relative_to(LAB) if deid_path.is_relative_to(LAB) else deid_path}")
    print(f"  → {map_path.relative_to(LAB) if map_path.is_relative_to(LAB) else map_path}（這一批 {len(mine)} 列）")
    print(f"  → {log_path.relative_to(LAB) if log_path.is_relative_to(LAB) else log_path}（{len(log)} 筆替換紀錄）")
    return 0


def check(paths: list, roster: pathlib.Path, review: pathlib.Path, allow: pathlib.Path, use_review: bool) -> int:
    """use_review=False 重現第一輪：不把人工複核清單算進「確定殘留」，也不套允許清單。"""
    terms = load_terms(roster, review, use_review)
    rx = term_regex(terms)
    allowed = {r["text"]: r["reason"] for r in read_csv(allow)} if use_review and allow.exists() else {}
    bad = 0
    for p in paths:
        rows = read_csv(p)
        if rows and not {"id", "text"} <= set(rows[0]):
            # 不是回饋格式（例如名冊、對照表）：報出來並算失敗，不要崩潰（2026-12-03）
            print(f"== {p}：不是回饋格式（缺 id 或 text 欄），可能是放錯資料夾的名冊或對照表；判為不通過")
            bad += 1
            continue
        hard, soft, skipped = [], [], []
        for r in rows:
            for field in ("tenant", "text"):
                s = r.get(field, "")
                for label, _, rule in RULES:
                    hard += [(r["id"], label, m.group(0), s, m.start()) for m in rule.finditer(s)]
                hard += [(r["id"], "名冊／複核", m.group(0), s, m.start()) for m in rx.finditer(s)]
                for label, rule in SOFT:
                    for m in rule.finditer(s):
                        hit = m.group(0)
                        if label == "英文名" and hit in KNOWN_WORDS:
                            continue
                        (skipped if hit in allowed else soft).append((r["id"], label, hit, s, m.start()))
        print(f"== {p}（{len(rows)} 列）")
        print(f"確定殘留（規則或名冊抓得到卻還在）：{len(hard)}")
        for fb, label, hit, s, pos in hard:
            print(f"  {fb:7} {label:6} 「{hit}」  …{snippet(s, pos, hit)}…")
        print(f"疑似（需要人判斷）：{len(soft)}")
        for fb, label, hit, s, pos in soft:
            print(f"  {fb:7} {label:6} 「{hit}」  …{snippet(s, pos, hit)}…")
        print(f"已列入允許清單而略過：{len(skipped)}" + ("（" + "、".join(sorted({h for _, _, h, _, _ in skipped})) + "）" if skipped else ""))
        bad += len(hard) + len(soft)
    return 1 if bad else 0


def snippet(s: str, pos: int, hit: str, width: int = 12) -> str:
    return s[max(0, pos - width): pos + len(hit) + width].replace("\n", "⏎")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+", type=pathlib.Path)
    ap.add_argument("--check", action="store_true", help="掃描已去識別的 CSV，列出殘留的疑似個資")
    ap.add_argument("--no-review", action="store_true", help="不套用人工複核清單與允許清單（重現第一輪）")
    ap.add_argument("--out-dir", type=pathlib.Path, default=FB_DIR, help="輸出到 <out-dir>/deid/ 與 <out-dir>/private/")
    ap.add_argument("--roster", type=pathlib.Path, default=FB_DIR / "private" / "roster.csv")
    ap.add_argument("--review", type=pathlib.Path, default=FB_DIR / "private" / "review_terms.csv")
    ap.add_argument("--allow", type=pathlib.Path, default=FB_DIR / "private" / "check_allow.csv")
    a = ap.parse_args()
    if a.check:
        return check(a.files, a.roster, a.review, a.allow, not a.no_review)
    for f in a.files:
        deidentify(f, a.out_dir, a.roster, a.review, not a.no_review)
    return 0


if __name__ == "__main__":
    sys.exit(main())
