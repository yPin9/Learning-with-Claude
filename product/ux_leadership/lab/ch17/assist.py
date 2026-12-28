"""同一批人，把「靠提示完成」算成功或不算，完成率差多少。合成資料。"""
import csv
import sys

sys.path.insert(0, "ch06")
from interval import adjusted

rows = list(csv.DictReader(open("ch17/observed_v1.csv", encoding="utf-8")))
source = {(r["participant"], r["task"]): r for r in csv.DictReader(open("data/usability_sessions.csv", encoding="utf-8")) if r["version"] == "v1"}
for r in rows:  # 紀錄表的數字必須和全課共用的資料一致
    s = source[r["participant"], r["task"]]
    assert [r[k] for k in ("success", "seconds", "errors", "seq")] == [s[k] for k in ("success", "seconds", "errors", "seq_1to7")]
print("任務  獨立完成        提示後完成也算    再加上示範後完成")
for t in ("T1", "T2", "T3", "T4"):
    g = [r for r in rows if r["task"] == t]
    x = [sum(r["success"] == "1" for r in g)]
    for lv in ("2", "3"):
        x.append(x[-1] + sum(r["assist"] == lv for r in g))
    print(f"{t}    " + "    ".join(f"{k}/8 {adjusted(k, 8)[0]:>3.0%}～{adjusted(k, 8)[1]:<4.0%}" for k in x))
