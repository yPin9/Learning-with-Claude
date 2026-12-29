"""檢查給董事會的一頁。用法：memo_check.py 檔案.md　看得到格式、數字與出處，看不到你漏說了什麼。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from facts import facts
from ellab.docs import sections, vague

JARGON = ["Kubernetes", "K8s", "Kafka", "DORA", "SLO", "覆蓋率", "部署頻率", "技術債", "重構", "微服務", "前置時間", "變更", "PR", "API", "中位數"]
DATE = r"\d{4}-\d\d-\d\d|\d{4} 年|\d+ 月 \d+ 日|\d+ 月"
NUM = r"\d[\d,]*(?:\.\d+)?"
num = lambda s: [float(x.replace(",", "")) for x in re.findall(NUM, s)]


def check(text):
    sec, bad = sections(text), []
    part = lambda k: next((v for t, v in sec.items() if k in t), "")
    body = "\n".join(v for t, v in sec.items() if "附錄" not in t)
    items = re.findall(r"(?m)^- (.+)$", body)
    if not re.search(rf"(?m)^- 請求.*({DATE})", part("請你們")): bad.append("沒有請求，或請求沒有日期")
    unknown = re.findall(r"(?m)^- (.+)$", part("不知道"))
    if not unknown: bad.append("沒有寫不知道的事")
    bad += [f"不知道的事沒有寫哪天會知道：{u[:12]}…" for u in unknown if not re.search(DATE, u)]
    if w := [j for j in JARGON if j in body]: bad.append("術語：" + "、".join(w))
    if w := vague(body): bad.append("空話：" + "、".join(w))
    if (n := len(re.sub(r"\s", "", body))) > 750: bad.append(f"正文 {n} 字，超過一頁")
    rows = {c[0]: c for c in ([x.strip() for x in r.strip("|").split("|")] for r in part("附錄").splitlines() if re.match(r"\|\s*\d", r))}
    truth = facts()
    for it in items:
        for s in re.split(r"(?<=[；。])|(?<=\])[，]", it):
            refs, clean = re.findall(r"\[(\d+)\]", s), re.sub(rf"\[\d+\]|{DATE}", "", s)
            nums = num(clean)
            if nums and not refs: bad.append(f"數字沒有出處：{s.strip()[:20]}…")
            for r in refs:
                if r not in rows or len(rows[r]) < 5 or not all(rows[r][:5]): bad.append(f"[{r}] 在附錄裡沒有寫齊（算法、比較、來源）")
                elif extra := [x for x in nums if x not in num(rows[r][1])]: bad.append(f"[{r}] 正文的 {extra[0]:g} 和附錄不同")
    for r, c in rows.items():
        if r not in truth or num(c[1]) != [float(x) for x in truth[r][1]]: bad.append(f"[{r}] 附錄的數字和資料重算的不同")
    return bad


if __name__ == "__main__":
    fail = 0
    for a in sys.argv[1:] or sys.exit("用法：memo_check.py 檔案.md"):
        bad = check(Path(a).read_text(encoding="utf-8")); fail += bool(bad)
        print(("✗ " if bad else "✓ ") + Path(a).name + (f"：{len(bad)} 個問題" if bad else ""))
        for b in bad: print("   -", b)
    sys.exit(bool(fail))
