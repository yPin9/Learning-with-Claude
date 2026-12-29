"""合併之後四人各自替每一項打 0–4 分：單看一個人，和看四人平均，差多少。合成資料。"""
import csv
from itertools import combinations
from statistics import mean

WHO = ("A2", "B2", "C2", "D2")
rows = [r for r in csv.DictReader(open("ch16/findings.csv", encoding="utf-8")) if r["A2"]]
score = {r["code"]: [int(r[w]) for w in WHO] for r in rows}

print("[四個示範項目] 四人評分 → 平均（最高減最低）")
for c in ("UX-02", "UX-07", "UX-16", "UX-18"):
    s = score[c]
    print(f"  {c}  {s} → {mean(s):.2f}（{max(s) - min(s)}）")
same = mean(sum(s[i] == s[j] for s in score.values()) / len(score) for i, j in combinations(range(4), 2))
wide = [c for c, s in score.items() if max(s) - min(s) >= 2]
print(f"[一致程度] 兩人給出相同分數的比例，平均 {same:.0%}；最高與最低差 2 分以上：{len(wide)}/{len(score)} 項")
print("[誰來評，優先清單就變成誰的] 評 3 分以上的項目")
lists = []
for i, w in enumerate(WHO):
    top = {c for c, s in score.items() if s[i] >= 3}
    lists.append(top)
    print(f"  只看 {w[0]}：{len(top)} 項  {'、'.join(sorted(top))}")
print(f"  四份清單都有的：{'、'.join(sorted(set.intersection(*lists)))}；至少出現在一份的：{len(set.union(*lists))} 項")
avg = sorted((c for c, s in score.items() if mean(s) >= 2.5), key=lambda c: -mean(score[c]))
print(f"  看平均 2.5 分以上：{len(avg)} 項  {'、'.join(avg)}")
