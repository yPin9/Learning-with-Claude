"""校準調整紀錄檢查器：uv run python ch11/log_check.py 紀錄.md [期別]

每一筆等第變動都要有：依據的階梯條文、至少兩條有日期與來源的事實、反對意見、誰告訴本人、哪一天。
看不到的：事實挑得公不公平，以及「沒有被調的人」是不是也該調。
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows
from ellab.docs import fields, sections

NEED = ["調整", "依據", "反對意見", "告訴本人"]
NOT_A_REASON = ["能見度", "比較少看到", "沒什麼印象", "整體感覺", "相對表現", "分布", "太多 4", "名額", "請假", "遠端", "不在辦公室", "態度"]
FACT = re.compile(r"^  - \[(\d{4}-\d{2}-\d{2})\] .+（來源：.+）\s*$", re.M)


def check(text, period="2026H1"):
    bad, sec = [], sections(text)
    changed = {c["person_id"]: (c["proposed"], c["final"]) for c in rows("calibration") if c["period"] == period and c["proposed"] != c["final"]}
    seen = {}
    for title, body in sec.items():
        if m := re.search(r"P\d{2}", title):
            seen[m[0]] = body
    if not seen:
        return ["沒有任何一筆調整紀錄"]
    for pid, body in seen.items():
        f = fields(body)
        for k in NEED:
            if not f.get(k): bad.append(f"{pid} 缺「{k}」")
        if m := re.match(r"(\d)\s*→\s*(\d)", f.get("調整", "")):
            if pid in changed and changed[pid] != (int(m[1]), int(m[2])): bad.append(f"{pid} 的調整和 calibration.csv 對不上")
        if not re.search(r"E\d-\d", f.get("依據", "")): bad.append(f"{pid} 的依據沒有指到階梯的哪一條（例如 E3-2）")
        if len(FACT.findall(body)) < 2: bad.append(f"{pid} 有日期與來源的事實不到兩條")
        for w in NOT_A_REASON:
            if w in f.get("依據", ""): bad.append(f"{pid} 的依據用了不能當理由的說法：{w}")
        if f.get("告訴本人") and not re.search(r"\d{4}-\d{2}-\d{2}", f["告訴本人"]): bad.append(f"{pid} 沒寫哪一天告訴本人")
    return bad


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit("用法：log_check.py 紀錄.md [期別]")
    p = Path(sys.argv[1])
    bad = check(p.read_text(encoding="utf-8"), *sys.argv[2:3])
    print(f"{'✗' if bad else '✓'} {p.name}" + (f"：{len(bad)} 個問題" if bad else ""))
    for b in bad: print("   - " + b)
    sys.exit(1 if bad else 0)
