"""風險登錄的檢查：八格都要填，負責的是一個人，下次看的日子還沒過，不寫高中低。"""
import csv
import io
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import NOBODY

KEYS = ["risk", "effect", "basis", "guard", "owner", "trigger", "next_look", "accepted_by"]


def check(text, today="2027-01-15"):
    rows, bad = list(csv.DictReader(io.StringIO(text))), []
    if not rows: return ["一列都沒有"]
    if len(rows) > 8: bad.append(f"{len(rows)} 列，董事會讀不完")
    for r in rows:
        n = r["risk"] or "（沒有名字）"
        if miss := [k for k in KEYS if not (r.get(k) or "").strip()]: bad.append(f"{n}：沒有填 {'、'.join(miss)}"); continue
        if any(w in r["owner"] for w in NOBODY + ["、"]): bad.append(f"{n}：負責的不是一個人")
        if not re.fullmatch(r"\d{4}-\d\d-\d\d", r["next_look"]) or r["next_look"] <= today: bad.append(f"{n}：下次看的日子過了或不是日期")
        if re.fullmatch(r"[高中低]", r["basis"]): bad.append(f"{n}：依據只寫了「{r['basis']}」")
    return bad


if __name__ == "__main__":
    bad = check(Path(sys.argv[1]).read_text(encoding="utf-8"))
    print(("✗ " if bad else "✓ ") + Path(sys.argv[1]).name, *(f"\n   - {b}" for b in bad))
    sys.exit(bool(bad))
