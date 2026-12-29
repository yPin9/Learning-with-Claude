"""檢查一份技術策略。用法：python ch30/strategy_check.py 檔案.md [...]；0＝通過、1＝有缺、2＝沒給檔案。

看得到：有沒有寫、證據編號對不對得上、有沒有人名與日期。看不到：這一條會不會改變任何人的決定。
"""
import csv
import re
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from ellab.docs import NOBODY, fields, sections, vague

NEED = ["診斷", "方針", "放棄清單", "還沒決定", "什麼會讓我改變主意", "失效日"]
PARTS = ["內容", "因為", "放棄", "相反的做法", "擁有人", "回看日"]
SILLY = re.compile(r"^(不重視|不在乎|不管|忽略|放任|沒有)")


def evidence():
    with open(HERE / "evidence.csv", encoding="utf-8", newline="") as f:
        out = {r["id"]: r["fact"] for r in csv.DictReader(f)}
    if not out:
        raise ValueError("evidence.csv 是空的")
    return out


def day(s):
    m = re.search(r"\d{4}-\d{2}-\d{2}", s or "")
    try:
        return date.fromisoformat(m[0]) if m else None
    except ValueError:
        return None


def check(text):
    s, known = sections(text), evidence()
    bad = [f"缺「{k}」這一節，或內容是空的" for k in NEED if not s.get(k, "").strip()]
    diag, drop, end = s.get("診斷", ""), s.get("放棄清單", ""), day(s.get("失效日", ""))
    if diag and len(set(re.findall(r"\bE\d+", diag))) < 2:
        bad.append("診斷引用的證據不到兩條")
    dropped = dict(re.findall(r"^- (X\d+) (.+)$", drop, re.M))
    if drop.strip() and not dropped:
        bad.append("放棄清單沒有任何一項有編號（X1、X2……）")
    bad += [f"{k} 沒寫「什麼會改變決定」" for k, v in dropped.items() if not re.search(r"什麼會改變決定：\S", v)]
    rules = re.findall(r"(?ms)^### (G\d+)[^\n]*\n(.*?)(?=^### |\Z)", s.get("方針", ""))
    if s.get("方針", "").strip() and not 1 <= len(rules) <= 4:
        bad.append(f"有 {len(rules)} 條寫成 G 編號的方針；要 1 到 4 條")
    used = set()
    for gid, body in rules:
        f = fields(body)
        bad += [f"{gid} 缺「{k}」" for k in PARTS if not f.get(k)]
        ev, xs = re.findall(r"\bE\d+", f.get("因為", "")), re.findall(r"\bX\d+", f.get("放棄", ""))
        used |= set(xs)
        bad += [f"{gid} 引用不存在的證據 {e}" for e in ev if e not in known] + [f"{gid} 放棄的 {x} 不在清單上" for x in xs if x not in dropped]
        if f.get("因為") and not ev:
            bad.append(f"{gid} 的理由沒有證據編號")
        if f.get("放棄") and not xs:
            bad.append(f"{gid} 沒有放棄任何東西")
        if SILLY.match(f.get("相反的做法", "")):
            bad.append(f"{gid} 的相反做法沒有人會選，這條等於沒說")
        if any(w in f.get("擁有人", "") for w in NOBODY):
            bad.append(f"{gid} 的擁有人是「{f['擁有人']}」，要是一個人")
        back = day(f.get("回看日", ""))
        if f.get("回看日") and (not back or (end and back >= end)):
            bad.append(f"{gid} 的回看日不是日期，或不在失效日之前")
    bad += [f"{x} 沒有對應的方針，不知道為什麼放棄" for x in dropped if x not in used]
    if s.get("失效日", "").strip() and not end:
        bad.append("失效日不是 YYYY-MM-DD")
    if w := vague(text):
        bad.append(f"有空話：{'、'.join(w)}")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：strategy_check.py 檔案.md [...]"); sys.exit(2)
    fail = 0
    for a in sys.argv[1:]:
        bad = check(Path(a).read_text(encoding="utf-8")); fail += bool(bad)
        print(f"{'✗' if bad else '✓'} {Path(a).name}" + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad:
            print("   -", b)
    sys.exit(1 if fail else 0)
