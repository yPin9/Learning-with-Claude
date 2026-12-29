"""改善計畫檢查器：uv run python ch12/plan_check.py 計畫.md

看得到的：標準能不能觀察、有沒有要求零失誤、支援有沒有名字和日期、每週有沒有檢查點、
有沒有寫三種結果、本人有沒有地方寫意見。
看不到的：標準合不合理、支援有沒有真的發生、寫計畫的人是不是早就決定好結果。
"""
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import fields, sections, vague

TRAITS = ["態度", "積極", "主動性", "認真", "企圖心", "配合度", "負責任", "抗壓"]
ZERO = [r"(?<!\d)0 件", "零失誤", "零退回", "不可再", "全部準時", "不得再"]
NAMED = re.compile(r"^- (?!團隊|公司|大家|主管們|相關)([^：]{1,6})：")
bullets = lambda body: [l for l in body.splitlines() if l.startswith("- ")]
days = lambda s: [date(*map(int, m)) for m in re.findall(r"(\d{4})-(\d{2})-(\d{2})", s)]


def check(text):
    bad, sec, f = [], sections(text), fields(text)
    for k in ("標準", "支援", "檢查點", "結果", "簽名", "公司欠的"):
        if not bullets(sec.get(k, "")): bad.append(f"缺「{k}」")
    span = days(f.get("期間", ""))
    weeks = (span[1] - span[0]).days / 7 if len(span) == 2 else 0
    if not 4 <= weeks <= 26: bad.append("期間要有開始與結束，而且在 4～26 週之間")
    std = bullets(sec.get("標準", ""))
    if len(std) > 5: bad.append(f"標準有 {len(std)} 條，十週內沒有人能同時改這麼多")
    for l in std:
        tag = (re.match(r"- \[(S\d+)\]", l) or [None, l[2:10]])[1]
        if "怎麼看：" not in l: bad.append(f"{tag} 沒寫怎麼看，誰都可以說有或沒有")
        if not re.search(r"E\d-\d", l): bad.append(f"{tag} 沒有對照職級的哪一條")
        for w in dict.fromkeys(TRAITS + vague(l)):
            if w in l: bad.append(f"{tag} 評的是人，不是看得到的事：{w}")
        for z in ZERO:
            if re.search(z, l): bad.append(f"{tag} 要求零失誤，先量一下其他人做不做得到")
    sup = bullets(sec.get("支援", ""))
    named = [l for l in sup if NAMED.match(l) and re.search(r"\d+ 月 \d+ 日|\d{4}-\d{2}-\d{2}", l)]
    if len(named) < 2: bad.append(f"有名字也有日期的支援只有 {len(named)} 項，至少 2 項")
    if sup and "順延" not in sec["支援"]: bad.append("沒寫支援沒給到時怎麼辦")
    cp = sorted({d for l in bullets(sec.get("檢查點", "")) for d in days(l)[:1]})
    if len(span) == 2:
        marks = [span[0], *cp, span[1]]
        gap = max((b - a).days for a, b in zip(marks, marks[1:]))
        if gap > 10: bad.append(f"檢查點最長隔了 {gap} 天，問題會拖到最後才說")
        if any(not span[0] <= d <= span[1] for d in cp): bad.append("有檢查點落在期間外")
    for k in ("達成", "部分達成", "未達成"):
        if not re.search(rf"^- {k}：", sec.get("結果", ""), re.M): bad.append(f"「結果」沒寫「{k}」會怎樣")
    if not any(re.search("的意見$", k) and bullets(v) for k, v in sec.items()): bad.append("本人沒有地方寫意見")
    if len(bullets(sec.get("簽名", ""))) < 3: bad.append("簽名欄至少要有本人、主管、人資")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("用法：plan_check.py 計畫.md")
    p = Path(sys.argv[1])
    bad = check(p.read_text(encoding="utf-8"))
    print(f"{'✗' if bad else '✓'} {p.name}" + (f"：{len(bad)} 個問題" if bad else ""))
    for b in bad: print("   - " + b)
    sys.exit(1 if bad else 0)
