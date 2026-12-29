"""你的一週：三個時點，時間花在哪裡。"""
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import hours, rows

weeks = defaultdict(lambda: defaultdict(float))
plan, blocks = defaultdict(float), defaultdict(int)
for r in rows("calendar"):
    h = hours(r["start"], r["end"])
    weeks[r["week"]][r["category"]] += h
    plan[r["week"]] += h * r["planned"]
    blocks[r["week"]] += 1
cats = ["寫程式", "審查與救火", "一對一", "團隊會議", "跨團隊", "招募", "規劃與寫作", "行政"]
label = {"2026-01-12": "剛接派車隊", "2026-05-11": "四個月後", "2026-10-12": "工程總監"}
print("小時／週".ljust(8) + "".join(f"{label[w]:>8}" for w in sorted(weeks)))
for c in cats:
    print(f"{c:<8}" + "".join(f"{weeks[w][c]:>10.1f}" for w in sorted(weeks)))
print(f"{'合計':<8}" + "".join(f"{sum(weeks[w].values()):>10.1f}" for w in sorted(weeks)))
print(f"{'事先排好':<7}" + "".join(f"{plan[w] / sum(weeks[w].values()):>10.0%}" for w in sorted(weeks)))
print(f"{'平均一段':<7}" + "".join(f"{sum(weeks[w].values()) * 60 / blocks[w]:>8.0f} 分" for w in sorted(weeks)))
