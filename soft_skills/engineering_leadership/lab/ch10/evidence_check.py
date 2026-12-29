"""考績草稿檢查器：uv run python ch10/evidence_check.py 草稿.md

看得到的：有沒有日期、來源、缺口、主管責任，證據是不是擠在最後幾週，引用的變更編號是不是真的和這個人有關。
看不到的：證據選得公不公平、判斷對不對、有沒有漏掉重要的事。
"""
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.docs import fields, sections, vague

NEED = ["結果", "行為", "範圍", "還缺什麼", "主管欠的", "判斷"]
TRAITS = ["態度", "潛力", "聰明", "認真", "努力", "好相處", "配合度", "主動性", "不夠成熟", "有企圖心"]
LINE = re.compile(r"^- \[(\d{4}-\d{2}-\d{2})\] (.+?)（來源：(.+?)）\s*$")


def check(text):
    bad, f, sec = [], fields(text), sections(text)
    pid = f.get("代號", "")
    try:
        start, end = (datetime.fromisoformat(x.strip()) for x in f["期間"].split("～"))
    except (KeyError, ValueError):
        return ["缺「代號」與「期間：YYYY-MM-DD～YYYY-MM-DD」，其餘無法檢查"]
    prs = {p["pr_id"]: p for p in rows("prs")}
    dates, sources = [], set()
    for name in NEED:
        body = sec.get(name, "").strip()
        if not body:
            bad.append(f"缺「{name}」"); continue
        for w in TRAITS + vague(body):
            if w in body:
                bad.append(f"「{name}」用了形容人的詞或空話：{w}")
        if name == "判斷":
            if not re.search(r"E\d", body): bad.append("「判斷」沒有對照職級的要求")
            continue
        for l in [x for x in body.splitlines() if x.startswith("- ")]:
            m = LINE.match(l)
            if not m:
                bad.append(f"「{name}」有一條沒有日期或來源：{l[2:22]}…"); continue
            d = datetime.fromisoformat(m[1])
            if not start <= d <= end: bad.append(f"{m[1]} 不在考核期間內")
            if name != "主管欠的": dates.append(d)
            sources |= {s.strip() for s in re.split("[；、]", m[3])}
            for c in re.findall(r"C\d{5}", l):
                if c not in prs or pid not in (prs[c]["author"], prs[c]["reviewer"]): bad.append(f"{c} 查不到，或和 {pid} 無關")
    if len(dates) < 5: bad.append(f"可查的證據只有 {len(dates)} 條，至少 5 條")
    if len(sources) < 3: bad.append(f"來源只有 {len(sources)} 種，至少 3 種")
    late = sum(d > end - timedelta(days=42) for d in dates)
    if dates and late / len(dates) > .5: bad.append(f"{len(dates)} 條證據有 {late} 條在最後六週，前面四個半月發生了什麼？")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("用法：evidence_check.py 草稿.md")
    p = Path(sys.argv[1])
    bad = check(p.read_text(encoding="utf-8"))
    print(f"{'✗' if bad else '✓'} {p.name}" + (f"：{len(bad)} 個問題" if bad else ""))
    for b in bad: print("   - " + b)
    sys.exit(1 if bad else 0)
