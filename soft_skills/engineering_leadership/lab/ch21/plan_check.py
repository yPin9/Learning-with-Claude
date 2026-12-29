"""檢查一份上手計畫：看得見的證據、四層都有、陪的人撐得住、有第一個獨立決定。

用法：python ch21/plan_check.py 計畫.md [...]；0＝通過，1＝有問題，2＝沒給檔案或讀不到。
查得出格式與日期，查不出計畫適不適合這個人。
"""
import re
import sys
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows

LAYERS = ("環境", "程式", "領域", "人")
VAGUE = ("熟悉", "了解", "掌握", "融入", "熟讀", "適應", "跟上")
HOLIDAYS = {"2026-12-25", "2027-01-01"}
ROW = re.compile(r"^- (\d{4}-\d{2}-\d{2})｜([^｜]+)｜([^｜]+)｜([^｜]+)$")


def field(text, name):
    m = re.search(rf"^{name}：(\S+)", text, re.M)
    return m[1] if m else None


def check(text):
    bad = []
    start = field(text, "到職")
    try:
        start = datetime.fromisoformat(start or "")
    except ValueError:
        return ["沒有寫到職日（到職：YYYY-MM-DD）"]
    lines = [x for x in text.splitlines() if x.startswith("- 2")]
    items = [m.groups() for m in map(ROW.match, lines) if m]
    if len(items) != len(lines):
        bad.append(f"{len(lines) - len(items)} 列不是四欄（日期｜哪一層｜看得見的證據｜誰陪）")
    if len(items) < 6:
        bad.append(f"只有 {len(items)} 個里程碑，至少要 6 個")
    hired = {p["name"]: p["hired"] for p in rows("people")}
    buddy = field(text, "夥伴")
    if buddy not in hired:
        bad.append("夥伴沒有寫，或人事表裡沒有這個人")
    elif (start - hired[buddy]).days < 180:
        bad.append(f"夥伴{buddy}自己才到職 {(start - hired[buddy]).days} 天")
    if buddy and buddy == field(text, "主管"):
        bad.append("夥伴就是主管，不敢問主管的事沒有地方問")
    for layer in LAYERS:
        if not any(x[1] == layer for x in items):
            bad.append(f"沒有「{layer}」這一層")
    for day, _, proof, _ in items:
        d = datetime.fromisoformat(day)
        if not start <= d < start + timedelta(days=90):
            bad.append(f"{day} 不在到職後 90 天內")
        if d.weekday() >= 5 or day in HOLIDAYS:
            bad.append(f"{day} 不是上班日")
        hit = [v for v in VAGUE if v in proof]
        if hit:
            bad.append(f"{day}「{hit[0]}」看不見，改寫成做了什麼")
    if items:
        who, n = Counter(x[3] for x in items).most_common(1)[0]
        if n > len(items) / 2:
            bad.append(f"{n}/{len(items)} 個里程碑都靠{who}，這個人請假就停了")
    if "獨立決定" not in text:
        bad.append("沒有寫第一個獨立決定是什麼")
    return bad


def main(paths):
    if not paths:
        print("用法：python ch21/plan_check.py 計畫.md [...]")
        return 2
    code = 0
    for p in paths:
        try:
            bad = check(Path(p).read_text(encoding="utf-8"))
        except OSError as e:
            print(f"讀不到 {p}：{e.strerror}")
            return 2
        print(f"{Path(p).name}：" + ("通過" if not bad else f"{len(bad)} 個問題"))
        for b in bad:
            print(f"  ✗ {b}")
        code = code or bool(bad)
    return int(code)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
