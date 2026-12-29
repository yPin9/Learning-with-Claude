"""輸贏分析：結果、業務說的原因、客戶說的原因，以及 27 通電話撐得起多大的結論。"""
from ci import ci, closed
from pslib.fmt import pct, table

d = closed(); lost = d[d.result != "贏"]; k = d.result.value_counts(); n = len(d); r = lambda x, m: f"{x}/{m}＝{pct(x / m, 0)}（{pct(ci(x, m)[0], 0)}–{pct(ci(x, m)[1], 0)}）"
print(f"[結案的 {n} 筆連鎖商機] 括號是 95% 區間")
for a, x, m in [("贏，分母是全部", k["贏"], n), ("贏，分母只算有分出勝負的", k["贏"], k["贏"] + k["輸給競品"]), ("沒有決定，分母是全部", k["沒有決定"], n), ("沒有決定，分母是沒談成的", k["沒有決定"], len(lost))]: print(f"  {a}：{r(x, m)}")

print(f"[業務填的原因] 沒談成的 {len(lost)} 筆")
print("  " + "、".join(f"{a} {x}（{pct(x / len(lost), 0)}）" for a, x in lost.reason_by_sales.value_counts().items()))
t = lost[lost.interviewed == 1]; m = len(t)
if (t.reason_by_customer == "").any(): raise SystemExit("有電訪過卻沒有寫原因的商機")
print(f"[同一筆商機，兩種說法] 電訪過的 {m} 筆；列是客戶說的，欄是業務填的"); S = ["價格太高", "功能不足", "時機未到"]
table([[a, *[int(((t.reason_by_customer == a) & (t.reason_by_sales == s)).sum()) or "·" for s in S], x, f"{pct(ci(x, m)[0], 0)}–{pct(ci(x, m)[1], 0)}"] for a, x in t.reason_by_customer.value_counts(sort=True).sort_index().sort_values(ascending=False, kind="stable").items()],
      ["客戶說的", *S, "合計", "95% 區間"])
p = int((t.reason_by_customer == "價格").sum()); ps = int((t.reason_by_sales == "價格太高").sum()); q = t[t.result == "沒有決定"]; lead = int(q.reason_by_customer.isin(["沒有人負責導入", "擔心店長不用"]).sum())
print(f"  業務填「價格太高」的 {ps} 筆裡，客戶也說價格的 {int(((t.reason_by_sales == '價格太高') & (t.reason_by_customer == '價格')).sum())} 筆")
print(f"  「沒有決定」的 {len(q)} 筆：和導入有關（沒人負責、怕店長不用）{r(lead, len(q))}")
u = len(lost) - m
print(f"[沒打的 {u} 通] 全部都是價格 → 價格占 {pct((p + u) / len(lost), 0)}；全部都不是 → {pct(p / len(lost), 0)}")
print(f"  要讓價格過半，沒打的 {u} 家裡要有 {-(-(len(lost) // 2 + 1 - p) // 1)} 家說價格（{pct((len(lost) // 2 + 1 - p) / u, 0)}）；打過的是 {pct(p / m, 0)}")
