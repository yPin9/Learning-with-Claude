"""倖存者偏誤的兩種樣子。第一段用共用事件資料加假設；第二段是參數虛構的模擬。"""
import csv
import numpy as np
from interval import adjusted

ev = list(csv.DictReader(open("data/events.csv", encoding="utf-8")))
opened = len({r["attempt"] for r in ev})
ok = len({r["attempt"] for r in ev if r["event"] == "book_success"})
print(f"[沒打開表單的人] 事件裡看到 {opened} 次嘗試，訂到 {ok} 次（{ok / opened:.1%}）")
lo, hi = adjusted(ok, opened)
print(f"  95% 區間 {lo:.1%}～{hi:.1%}（把每次嘗試當成獨立，實際會再寬一點）")
for miss in (0.0, 0.1, 0.2, 0.3):
    print(f"  假設另外有 {miss:>3.0%} 的需求沒走到表單 → 全部需求裡自己訂到 {ok / opened * (1 - miss):.0%}")

print("[產品沒改、使用者也沒學會] 一萬人，每人的成功率固定不變；失敗後有四成的人不再自己訂")
rng = np.random.default_rng(66)
skill = rng.beta(2, 2, 10000)
stay = np.ones(10000, bool)
print("  第幾次  還在的人  這次的完成率")
for k in range(1, 7):
    win = rng.random(10000) < skill
    print(f"  {k:>4}    {stay.mean():>6.0%}    {win[stay].mean():>6.0%}")
    stay &= win | (rng.random(10000) > 0.4)
