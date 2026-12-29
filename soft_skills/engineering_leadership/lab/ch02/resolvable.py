"""檢查預測能不能判定：敘述裡的期限，和判定日對不對得上。"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ellab.data import rows

F = rows("forecasts")
SPAN = {"半年內": 182, "一季內": 91}
early = []
print("[期限對不上的敘述]")
for word, need in SPAN.items():
    x = [r for r in F if re.search(word, r["claim"])]
    gap = {(r["resolve_by"] - r["made"]).days for r in x}
    ok = [r for r in x if r["happened"]]
    early += ok
    print(f"  「{x[0]['claim']}」{len(x)} 筆：說的是 {need} 天，{'、'.join(map(str, sorted(gap)))} 天就判定；{len(ok)} 筆已經打勾")
hit = sum(r["happened"] for r in F)
print(f"  {hit} 個勾裡有 {len(early)} 個打得太早。最壞的情況是 {hit - len(early)}/{len(F)} = {(hit - len(early)) / len(F):.0%}，最好才是 {hit / len(F):.0%}")
r = next(r for r in F if r["forecast_id"] == "F26")
print(f"[同一天的兩筆] F26（{r['made']:%Y-%m-%d}）「{r['claim']}」{r['probability']:.0%} → {'發生' if r['happened'] else '沒有發生'}；決策紀錄「中位數低於 12 小時」70% → 沒有發生")
