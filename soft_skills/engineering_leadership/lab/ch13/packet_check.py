"""升遷材料檢查器：把證據逐條對到「下一級」的行為，指出哪一條還沒有人能作證。

uv run python ch13/packet_check.py 材料.md 階梯.md
"""
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.docs import fields, sections
from ladder_check import behaviors

EVID = re.compile(r"^- \[(E\d-\d)\] \[(\d{4}-\d{2}-\d{2})\] (.+)（來源：(.+?)）\s*$", re.M)


def check(packet, ladder):
    f = fields(packet)
    if not {"目標", "截止"} <= f.keys(): return None, ["材料要寫「目標」與「截止」"]
    need = next((behaviors(v) for k, v in sections(ladder).items() if k.startswith(f["目標"] + " ")), {})
    if not need: return None, [f"階梯裡沒有 {f['目標']} 的行為"]
    end, table = datetime.fromisoformat(f["截止"]), {k: [] for k in need}
    for k, d, what, src in EVID.findall(packet):
        d = datetime.fromisoformat(d)
        if k not in need: return None, [f"{k} 不是 {f['目標']} 的行為"]
        why = "太舊或晚於截止日" if not end - timedelta(days=365) <= d <= end else "只有本人說" if src == "本人" else "" if "好像" not in what else "沒有確認"
        table[k].append((what, why))
    return {k: (need[k], v) for k, v in table.items()}, [k for k, v in table.items() if not any(not w for _, w in v)]


if __name__ == "__main__":
    if len(sys.argv) < 3: sys.exit("用法：packet_check.py 材料.md 階梯.md")
    table, gaps = check(*(Path(p).read_text(encoding="utf-8") for p in sys.argv[1:3]))
    if table is None: sys.exit("✗ " + gaps[0])
    for k, (need, ev) in table.items():
        state = "有證據" if k not in gaps else f"不足（{ev[0][1]}）" if ev else "沒有證據"
        print(f"  {k} {state:<8} {need[:24]}…")
    print(f"{len(table) - len(gaps)}/{len(table)} 條有第三方可以作證" + (f"；還缺 {'、'.join(gaps)}" if gaps else ""))
    sys.exit(1 if gaps else 0)
