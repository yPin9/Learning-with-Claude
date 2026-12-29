"""公司過去的 16 個技術決定：有多少寫下來、有多少說過什麼時候回頭看。"""
import sys

sys.path.insert(0, ".")
from sdlab import costs

D = costs.read("decisions.csv"); n = len(D)
print(f"決定 {n} 個；有紀錄 {sum(d['written_down'] == '1' for d in D)}；約好檢查日 {sum(bool(d['check_by']) for d in D)}；檢查日已到且寫了結果 {sum(bool(d['check_by'] and d['actual']) for d in D)}")
none = [d for d in D if not d["check_by"]]
print(f"沒有檢查日的 {len(none)} 個：")
for d in none: print(f"  {d['id']} {d['day']} {d['decision']}（當時的理由：{d['expected']}）")
